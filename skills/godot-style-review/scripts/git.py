"""Descobre o que a branch mudou. Não tem regra nenhuma."""

from __future__ import annotations

import difflib
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from findings import CheckError, Finding
from project import read_text

# --- Acesso ao git: o que a branch mudou e como os arquivos eram antes ---


BASE_SOLUTION = (
    "informe outra com `--config base=<branch>`; o `git branch -a` mostra as que existem"
)

# Os valores do core.autocrlf que trocam CRLF por LF no commit.
AUTOCRLF_ON = ("true", "yes", "on", "1", "input")


@dataclass
class Change:
    path: str
    old_path: str | None  # None para arquivo novo


class Repository:
    """Acesso ao git a partir da pasta do projeto Godot."""

    def __init__(self, root: Path):
        self.root = root

    def _run(
        self, *arguments: str, env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess:
        command = ["git", "-C", str(self.root), *arguments]
        try:
            return subprocess.run(command, capture_output=True, env=env)
        except FileNotFoundError:
            raise CheckError("não encontrei o git", "instale-o e abra o terminal de novo") from None

    def _output(self, *arguments: str) -> bytes:
        result = self._run(*arguments)
        if result.returncode:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise CheckError(
                f"o comando `git {' '.join(arguments)}` falhou: {detail}",
                "resolva esse erro do git",
            )
        return result.stdout

    def _paths(self, *arguments: str) -> list[str]:
        output = self._output(*arguments).decode("utf-8", "surrogateescape")
        return [path for path in output.split("\0") if path]

    def check_exists(self) -> None:
        """Para com um erro se a pasta não estiver num repositório git."""
        # Em inglês, para reconhecer a mensagem do git em qualquer computador.
        result = self._run("rev-parse", "--git-dir", env={**os.environ, "LC_ALL": "C"})
        if result.returncode and b"not a git repository" in result.stderr:
            raise CheckError(
                "esta pasta não está num repositório git",
                "rode `git init` e faça um commit, ou use a skill num projeto clonado",
            )

    def default_base(self) -> str:
        result = self._run("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        if result.returncode:
            raise CheckError(
                "não encontrei a branch padrão do remoto (origin/HEAD)",
                "rode `git remote set-head origin -a` ou use `--config base=<branch>`",
            )
        return result.stdout.decode("utf-8").strip()

    def starting_point(self, base: str) -> str:
        """O commit em que a branch atual saiu da branch de comparação."""
        if self._run("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode:
            raise CheckError(f"não encontrei a branch de comparação `{base}`", BASE_SOLUTION)
        result = self._run("merge-base", base, "HEAD")
        if result.returncode:
            raise CheckError(f"a branch atual não tem commits em comum com `{base}`", BASE_SOLUTION)
        return result.stdout.decode("ascii").strip()

    def files(self) -> list[str]:
        paths = self._paths("ls-files", "-z", "--cached", "--others", "--exclude-standard")
        return sorted({path for path in paths if (self.root / path).is_file()})

    def files_at(self, commit: str) -> list[str]:
        """Os arquivos do projeto naquele commit."""
        return self._paths("ls-tree", "-r", "-z", "--name-only", commit)

    def old_text(self, commit: str, path: str) -> str:
        return self._output("show", f"{commit}:./{path}").decode("utf-8", "surrogateescape")

    def text_to_commit(self, path: str) -> str:
        """O arquivo com as quebras de linha que o git vai guardar no commit.

        No Windows, é comum o arquivo ter CRLF na pasta e LF no repositório.
        """
        text = read_text(self.root, path)
        if "\r\n" in text and self._converts_to_lf(path):
            return text.replace("\r\n", "\n")
        return text

    def _converts_to_lf(self, path: str) -> bool:
        """Diz se o git troca CRLF por LF no commit, pelo .gitattributes ou pelo core.autocrlf."""
        options = ("--eol", "-z", "--cached", "--others")
        output = self._paths("--literal-pathspecs", "ls-files", *options, "--", path)
        # Cada item é como `i/lf    w/crlf  attr/text=auto eol=lf`, um tab e o caminho.
        match = output and re.match(r"i/(\S*)\s+w/\S*\s+attr/([^\t]*)\t", output[0])
        if not match:
            return False
        in_index, attributes = match.group(1), match.group(2).split()
        if "-text" in attributes:
            return False
        if "text" in attributes:
            return True
        config = self._run("config", "core.autocrlf").stdout.decode("utf-8", "replace")
        is_automatic = "text=auto" in attributes or config.strip().lower() in AUTOCRLF_ON
        # Na conversão automática, o git não mexe num arquivo que já está no repositório com CRLF.
        return is_automatic and in_index not in ("crlf", "mixed")

    def changes(self, commit: str) -> list[Change]:
        """Mudanças desde o commit, incluindo o que não foi commitado e os arquivos novos."""
        fields = iter(self._paths("diff", "--name-status", "-z", "-M", "--relative", commit))
        changes, deleted = [], []
        for status in fields:
            path = next(fields)
            if status[0] in "RC":
                changes.append(Change(next(fields), path))
            elif status[0] == "D":
                deleted.append(path)
            else:
                changes.append(Change(path, None if status[0] == "A" else path))
        for path in self._paths("ls-files", "-z", "--others", "--exclude-standard"):
            old_path = self._moved_from(path, deleted, commit)
            if old_path is not None:
                deleted.remove(old_path)
            changes.append(Change(path, old_path))
        changes = [change for change in changes if (self.root / change.path).is_file()]
        return sorted(changes, key=lambda change: change.path)

    def _moved_from(self, path: str, deleted: list[str], commit: str) -> str | None:
        """Reconhece um arquivo movido que o git ainda vê como apagado e novo."""
        for old_path in deleted:
            if Path(old_path).name == Path(path).name:
                return old_path
        if not path.endswith(".gd"):
            return None
        new_lines = _lines(read_text(self.root, path))
        for old_path in deleted:
            if old_path.endswith(".gd"):
                old_lines = _lines(self.old_text(commit, old_path))
                if difflib.SequenceMatcher(None, old_lines, new_lines).ratio() >= 0.5:
                    return old_path
        return None


# --- Separa o que a branch mudou do que já existia antes dela ---


class LineChanges:
    """Compara as duas versões de um arquivo, linha por linha."""

    def __init__(self, old: list[str], new: list[str]):
        self.changed: set[int] = set()
        self.removed_after: set[int] = set()  # havia linhas removidas logo depois desta
        self.old_line: dict[int, int] = {}
        matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
        for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
            if tag == "equal":
                for offset in range(new_end - new_start):
                    self.old_line[new_start + offset + 1] = old_start + offset + 1
            elif tag == "delete":
                self.removed_after.add(new_start)
            else:
                self.changed.update(range(new_start + 1, new_end + 1))

    def touches(self, finding: Finding) -> bool:
        if finding.line in self.changed:
            return True
        if finding.span is None:
            return False
        first, last = finding.span
        return any(first <= line <= last for line in self.changed) or any(
            first <= line < last for line in self.removed_after
        )


def compare(old_text: str, new_text: str) -> LineChanges:
    return LineChanges(_lines(old_text), _lines(new_text))


def _lines(text: str) -> list[str]:
    """As linhas, sem a diferença entre CRLF e LF, que faria todas parecerem mudadas."""
    return [line.removesuffix("\r") for line in text.split("\n")]


def keep_from_branch(
    findings: list[Finding], old_findings: list[Finding], changes: LineChanges
) -> list[Finding]:
    """Deixa só o que está numa modificação da branch ou não existia antes dela."""
    before = {(finding.rule.id, finding.line) for finding in old_findings}
    return [
        finding
        for finding in findings
        if changes.touches(finding)
        or (finding.rule.id, changes.old_line.get(finding.line)) not in before
    ]
