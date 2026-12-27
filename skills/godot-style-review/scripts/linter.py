"""Roda as regras nas mudanças da branch."""

from __future__ import annotations

import re
from pathlib import Path

from findings import CheckError, Finding, Result, UnreadableCodeError
from git import Change, Repository, compare, keep_from_branch
from issue_link import unreadable_code_link
from parser import Script
from project import ADDONS, Project, is_code, names_in, read_script, read_text, script_uids
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE
from rules.utils.name_usage import Usage
from rules.utils.source_file import SourceFile

# Os arquivos que a branch não mudou e o script não consegue ler: caminho -> aviso.
Unreadable = dict[str, str]


def _unreadable_warning(error: UnreadableCodeError) -> str:
    link = unreadable_code_link("relate o problema", error.reason)
    return (
        f"{error.problem}; a branch não o mudou, e a revisão continuou sem conferi-lo; "
        f"se o Godot abre esse arquivo sem erro, {link}"
    )


# --- Confere as regras do guia nas mudanças da branch ---

GODOT_FILE_SUFFIXES = {".gd", ".tscn", ".tres", ".gdshader"}


def check_official_style_guide(
    repository: Repository, commit: str, unreadable: Unreadable
) -> list[Result]:
    """Os resultados das mudanças feitas depois de `commit`. Preenche o `unreadable`."""
    return _ProjectChecker(repository, commit, unreadable).check()


def check_script(path: str, script: Script, project: Project) -> list[Finding]:
    """Todos os resultados de um arquivo .gd, sem olhar o que a branch mudou."""
    return OFFICIAL_STYLE_GUIDE.check_script(SourceFile(path, script, project))


class _ProjectChecker:
    def __init__(self, repository: Repository, commit: str, unreadable: Unreadable):
        self.root = repository.root
        self.repository = repository
        self.commit = commit
        self.unreadable = unreadable
        self.changes = [
            change for change in repository.changes(commit) if not change.path.startswith(ADDONS)
        ]
        self._read_projects()

    def check(self) -> list[Result]:
        results = []
        for change in self.changes:
            found = self._check_file_name(change)
            if change.path.endswith(".gd"):
                found += self._check_script(change)
            elif change.path.endswith(".tscn"):
                found += self._check_scene(change)
            found.sort(key=lambda finding: finding.line)
            results += [(change.path, finding) for finding in found]
        return results

    def _read_projects(self) -> None:
        """Lê o projeto como está agora e como era antes da branch."""
        paths = self.repository.files()
        # Os addons só servem para saber o que uma classe do projeto herda deles.
        texts = {path: read_text(self.root, path) for path in paths if is_code(path)}
        words = {
            path: self._names_in(path, text)
            for path, text in texts.items()
            if not path.startswith(ADDONS)
        }
        uids = script_uids(self.root, paths)
        self.project = Project(words, uids, texts)

        old_words, old_texts = dict(words), dict(texts)
        for change in self.changes:
            old_words.pop(change.path, None)
            old_texts.pop(change.path, None)
        for change in self.changes:
            if change.old_path and is_code(change.old_path):
                try:
                    old_text = self.repository.old_text(self.commit, change.old_path)
                    old_texts[change.old_path] = old_text
                    old_words[change.old_path] = names_in(change.old_path, old_text)
                except CheckError:
                    old_words[change.old_path] = set()
        self.old_project = Project(old_words, uids, old_texts)

    def _names_in(self, path: str, text: str) -> set[str]:
        """Os nomes de um arquivo. Um erro só para a revisão se a branch mudou o arquivo."""
        try:
            return names_in(path, text)
        except UnreadableCodeError as error:
            if any(change.path == path for change in self.changes):
                raise
            self.unreadable[path] = _unreadable_warning(error)
            return set(re.findall(r"\w+", text))

    def _check_file_name(self, change: Change) -> list[Finding]:
        is_renamed = not change.old_path or Path(change.old_path).name != Path(change.path).name
        is_imported = (self.root / f"{change.path}.import").is_file()
        if is_renamed and (Path(change.path).suffix in GODOT_FILE_SUFFIXES or is_imported):
            return OFFICIAL_STYLE_GUIDE.check_file_name(change.path)
        return []

    def _check_script(self, change: Change) -> list[Finding]:
        text = self.repository.text_to_commit(change.path)
        found = check_script(change.path, read_script(change.path, text), self.project)
        if change.old_path is None:
            return found
        old_text = self.repository.old_text(self.commit, change.old_path)
        try:
            old_found = check_script(change.old_path, Script(old_text), self.old_project)
        except CheckError:
            old_found = []
        return keep_from_branch(found, old_found, compare(old_text, text))

    def _check_scene(self, change: Change) -> list[Finding]:
        text = read_text(self.root, change.path)
        found = OFFICIAL_STYLE_GUIDE.check_scene(text)
        if not found or change.old_path is None:
            return found
        old_text = self.repository.old_text(self.commit, change.old_path)
        old_found = OFFICIAL_STYLE_GUIDE.check_scene(old_text)
        return keep_from_branch(found, old_found, compare(old_text, text))


# --- Confere as regras personalizadas nas mudanças da branch ---


def check_custom_rules(
    repository: Repository, commit: str, unreadable: Unreadable
) -> list[Result]:
    """Os resultados das mudanças feitas depois de `commit`. Preenche o `unreadable`."""
    root = repository.root
    changes = {change.path: change for change in repository.changes(commit)}
    paths = repository.files()
    texts = {path: read_text(root, path) for path in paths if is_code(path)}
    for path in changes:
        if path.endswith(".gd") and not path.startswith(ADDONS):
            read_script(path, texts[path])  # para com o erro se a mudança não puder ser lida

    old_texts = {}
    for path in repository.files_at(commit):
        if is_code(path):
            is_same = path in texts and path not in changes
            old_texts[path] = texts[path] if is_same else repository.old_text(commit, path)

    uids = script_uids(root, paths)
    usage = Usage(texts, uids)
    for path in usage.unreadable:
        if not path.startswith(ADDONS):
            try:
                read_script(path, texts[path])
            except UnreadableCodeError as error:
                unreadable[path] = _unreadable_warning(error)
    found = CUSTOM_RULES.check_project(usage)
    old_found = check_texts(old_texts, uids)
    results = []
    for path in sorted(found):
        if path.startswith(ADDONS):
            continue
        kept = found[path]
        # Um arquivo que não mudou também entra: a branch pode ter tirado o último uso dele.
        old_path = changes[path].old_path if path in changes else path
        if old_path is not None:
            old = old_found.get(old_path, [])
            kept = keep_from_branch(kept, old, compare(old_texts[old_path], texts[path]))
        results += [(path, finding) for finding in sorted(kept, key=lambda f: f.line)]
    return results


def check_texts(texts: dict[str, str], uids: dict[str, str]) -> dict[str, list[Finding]]:
    """Todos os resultados de cada arquivo, sem olhar o que a branch mudou."""
    return CUSTOM_RULES.check_project(Usage(texts, uids))
