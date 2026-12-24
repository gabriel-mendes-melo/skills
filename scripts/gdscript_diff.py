"""Parte comum aos scripts das skills que revisam GDScript.

Lê o código, descobre o que a branch atual mudou num projeto Godot e mostra os resultados. Não tem
regra nenhuma: cada script traz as suas.
"""

from __future__ import annotations

import argparse
import difflib
import os
import posixpath
import re
import subprocess
import sys
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

REQUIRED = "obrigatório"
RECOMMENDED = "recomendado"
REVIEW = "a revisar"

# Máximo de resultados mostrados por execução, quando não há `--max-results`.
MAX_RESULTS = 30

TAB_WIDTH = 4

# Métodos virtuais do Godot 4.8 que qualquer nó ou objeto pode sobrescrever.
ENGINE_VIRTUALS = set(
    """
    _init _static_init _get _set _get_property_list _notification _property_can_revert
    _property_get_revert _to_string _validate_property _iter_init _iter_next _iter_get
    _accessibility_get_contextual_info _can_drop_data _draw _drop_data _enter_tree _exit_tree
    _finalize _get_accessibility_configuration_warnings _get_accessibility_container_name
    _get_configuration_warnings _get_cursor_shape _get_drag_data
    _get_focused_accessibility_element _get_maximum_size _get_minimum_size _get_tooltip
    _get_tooltip_auto_translate_mode_at _gui_input _has_point _initialize _input _input_event
    _integrate_forces _make_custom_tooltip _mouse_enter _mouse_exit _mouse_shape_enter
    _mouse_shape_exit _physics_process _process _ready _shortcut_input _structured_text_parser
    _unhandled_input _unhandled_key_input
    """.split()
)

# Métodos virtuais de classes específicas do Godot 4.8. Num script que não estende essas classes,
# o mesmo nome pode ser só um método privado.
CLASS_SPECIFIC_VIRTUALS = set(
    """
    _activate_feed _add_frame _allow_amends _apply_changes _backspace _begin_customize_resources
    _begin_customize_scenes _begin_handle_action _breakpoint_set_in_tree
    _breakpoints_cleared_in_tree _build _can_be_hidden _can_commit_handle_on_click
    _can_do_next_pass _can_generate_small_preview _can_handle _can_import_threaded
    _can_use_render_priority _capture _checkout_branch _clear _clear_highlighting_cache _commit
    _commit_handle _commit_subgizmos _compute_cost _confirm_code_completion _convert
    _converts_to _copy _create _create_branch _create_gizmo _create_mesh_array _create_remote
    _customize_resource _customize_scene _customize_strings _cut _deactivate_feed
    _disable_plugin _discard_file _draw_editor_gizmo _draw_port _draw_rect _draw_rect_region
    _edit _enable_plugin _end_customize_resources _end_customize_scenes
    _end_generate_apple_embedded_project _estimate_cost _execute _exists _export_begin
    _export_end _export_file _fetch _filter_code_completion_candidates _filter_neighbor
    _forward_3d_draw_over_viewport _forward_3d_force_draw_over_viewport _forward_3d_gui_input
    _forward_canvas_draw_over_viewport _forward_canvas_force_draw_over_viewport
    _forward_canvas_gui_input _generate _generate_from_path
    _generate_small_preview_automatically _get_aabb _get_allowed_size_flags_horizontal
    _get_allowed_size_flags_vertical _get_android_dependencies
    _get_android_dependencies_maven_repos _get_android_libraries
    _get_android_manifest_activity_element_contents
    _get_android_manifest_application_element_contents _get_android_manifest_element_contents
    _get_audio_mix_rate _get_audio_speaker_mode _get_bar_beats _get_beat_count
    _get_blend_shape_count _get_blend_shape_name _get_bpm _get_branch_list _get_breakpoints
    _get_build_dependencies _get_caption _get_category _get_channels _get_child_by_name
    _get_child_nodes _get_classes_used _get_code _get_component_type _get_configuration
    _get_connection_line _get_contents_minimum_size _get_current_branch_name
    _get_customization_configuration_hash _get_data _get_default_input_port _get_dependencies
    _get_depth _get_description _get_diff _get_draw_rect _get_export_features
    _get_export_option_visibility _get_export_option_warning _get_export_options
    _get_export_options_overrides _get_extensions _get_file_extensions _get_format
    _get_format_version _get_formats _get_func_code _get_gizmo_name _get_global_code
    _get_handle_name _get_handle_value _get_header _get_height _get_image _get_import_options
    _get_import_order _get_importer_name _get_input_port_count _get_input_port_default_value
    _get_input_port_name _get_input_port_type _get_internal_import_options
    _get_internal_option_update_view_required _get_internal_option_visibility
    _get_ip_modification _get_layer_data _get_layered_type _get_layers _get_length
    _get_line_diff _get_line_syntax_highlighting _get_loop_count _get_menu_options _get_message
    _get_mipmap_count _get_mix_rate _get_modified_files_data _get_name _get_option_visibility
    _get_output_port_count _get_output_port_name _get_output_port_type _get_parameter
    _get_parameter_default_value _get_parameter_list _get_playback_position _get_plugin_icon
    _get_plugin_name _get_plural_message _get_preset_count _get_preset_name
    _get_previous_commits _get_priority _get_property_count _get_property_default_index
    _get_property_name _get_property_options _get_recognized_extensions _get_remotes
    _get_resource_script_class _get_resource_type _get_resource_uid _get_return_icon_type
    _get_rid _get_save_extension _get_shader_mode _get_shader_rid _get_state _get_stream_name
    _get_stream_sampling_rate _get_structure_data _get_subgizmo_transform
    _get_supported_extensions _get_supported_languages _get_surface_count _get_tags _get_texture
    _get_unsaved_status _get_vcs_name _get_visible_name _get_width _get_window_layout
    _goto_script_line _handle_menu_selected _handle_unicode_input _handles _handles_file
    _handles_type _has_alpha _has_capture _has_filter _has_gizmo _has_loop _has_main_screen
    _has_mipmaps _has_valid_configuration _import _import_scene _instantiate
    _instantiate_playback _internal_process _is_active _is_available _is_handle_highlighted
    _is_highend _is_in_input_hotzone _is_in_output_hotzone _is_monophonic _is_node_hover_valid
    _is_parameter_read_only _is_paused _is_pixel_opaque _is_playing _is_selectable_when_hidden
    _load _load_layout_from_config _log_error _log_message _make_tooltip_for_path _make_visible
    _mix _mix_resampled _parse_begin _parse_category _parse_end _parse_file _parse_group
    _parse_property _paste _paste_primary_clipboard _play _popup_menu _post_import _post_process
    _post_process_key_value _pre_process _pressed _process_custom_fx _process_modification
    _process_modification_with_delta _process_silence _propagate_input_event _pull _push _query
    _recognize _recognize_path _redraw _remove_branch _remove_remote _rename_dependencies
    _render_callback _request_code_completion _reset_state _run _run_scene _save
    _save_external_data _save_layout_to_config _seek _set_aabb _set_audio_track
    _set_blend_shape_name _set_capacity _set_create_options _set_credentials _set_format
    _set_handle _set_normal _set_parameter _set_path_cache _set_paused _set_read_only _set_state
    _set_subgizmo_transform _set_uid _set_vertex _set_window_layout _setup_local_to_scene
    _setup_modification _setup_session _should_update_export_options _shut_down
    _skeleton_changed _stage_file _start _stop _subgizmos_intersect_frustum
    _subgizmos_intersect_ray _supports_platform _surface_get_array_index_len
    _surface_get_array_len _surface_get_arrays _surface_get_blend_shape_arrays
    _surface_get_format _surface_get_lods _surface_get_material _surface_get_primitive_type
    _surface_set_material _tag_used_streams _test_mask _tick _tile_data_runtime_update _toggle
    _toggled _unstage_file _update _update_android_prebuilt_manifest _update_cache _update_cells
    _update_layout _update_layout_and_slot _update_property _use_tile_data_runtime_update
    _validate_bone_names _value_changed _write_begin _write_end _write_frame
    """.split()
)


class CheckError(Exception):
    """Falha que impede a conferência. O script para e mostra a mensagem."""


# --------------------------------------------------------------------------------------------------
# Leitura do GDScript: texto -> tokens -> instruções
# --------------------------------------------------------------------------------------------------

KEYWORDS = set(
    """
    if elif else for while match when break continue pass return class class_name extends is in as
    signal func static const enum var await and or not breakpoint
    """.split()
)
VALUE_ENDINGS = {")", "]", "}"}
OPENERS = {"(": ")", "[": "]", "{": "}"}
STANDALONE_ANNOTATIONS = {
    "@tool",
    "@icon",
    "@static_unload",
    "@export_group",
    "@export_subgroup",
    "@export_category",
    "@warning_ignore_start",
    "@warning_ignore_restore",
}

NUMBER_RE = re.compile(
    r"0[xX][0-9a-fA-F_]+|0[bB][01_]+"
    r"|\d[\d_]*(?:\.\d[\d_]*|\.(?=[eE][+-]?\d)|\.(?![.\w]))?(?:[eE][+-]?\d[\d_]*)?"
    r"|\.\d[\d_]*(?:[eE][+-]?\d[\d_]*)?"
)
# Aceita também os sinais que alguns alfabetos combinam com as letras.
NAME_RE = re.compile(r"[^\W\d](?:\w|[^\x00-\x7f\s])*")
NODE_PATH_RE = re.compile(
    r"""(?:\$%?|%)(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'"""
    r"""|(?:\.\.|[^\W\d]\w*)(?:/%?(?:\.\.|\w+))*)"""
)
OPERATOR_RE = re.compile(
    r"\*\*=|<<=|>>=|\.\.\.|\.\.|\*\*|:=|->|==|!=|<=|>=|&&|\|\||<<|>>"
    r"|\+=|-=|\*=|/=|%=|&=|\|=|\^=|[-+*/%=<>&|^~!.,:;()\[\]{}]"
)


# Os bytes que não são UTF-8 são lidos como estes caracteres (`surrogateescape`).
NOT_UTF8_RE = re.compile(r"[\udc80-\udcff]")


@dataclass(eq=False)
class Token:
    kind: str  # name, number, string, path, op, annotation, comment, newline, continuation
    text: str
    line: int
    col: int
    end_line: int
    end_col: int

    @property
    def is_value_end(self) -> bool:
        """Diz se um valor pode terminar neste token."""
        if self.kind in ("number", "string", "path"):
            return True
        if self.kind == "name":
            return self.text not in KEYWORDS
        return self.text in VALUE_ENDINGS


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    pos, line, line_start = 0, 1, 0
    previous: Token | None = None
    size = len(text)

    while pos < size:
        char = text[pos]
        if char in " \t\r\f":
            pos += 1
            continue
        start_line, start_col = line, pos - line_start
        after_value = previous is not None and previous.is_value_end

        if char == "\n":
            kind, end = "newline", pos + 1
        elif char == "\\":
            match = re.compile(r"\\\r?\n").match(text, pos)
            if not match:
                raise CheckError(f"linha {line}: `\\` fora do fim da linha")
            kind, end = "continuation", match.end()
        elif char == "#":
            end = text.find("\n", pos)
            end = size if end < 0 else end
            if text[end - 1] == "\r":
                end -= 1
            kind = "comment"
        elif quote := re.compile(r"[r&^]?(\"\"\"|'''|\"|')").match(text, pos):
            kind, end = "string", _string_end(text, quote, line)
        elif char == "@" and (name := NAME_RE.match(text, pos + 1)):
            kind, end = "annotation", name.end()
        elif char in "$%" and not after_value and (path := NODE_PATH_RE.match(text, pos)):
            kind, end = "path", path.end()
        elif char in ".0123456789" and not (char == "." and after_value) and (
            number := NUMBER_RE.match(text, pos)
        ):
            kind, end = "number", number.end()
        elif name := NAME_RE.match(text, pos):
            kind, end = "name", name.end()
        elif operator := OPERATOR_RE.match(text, pos):
            kind, end = "op", operator.end()
        elif NOT_UTF8_RE.match(char):
            raise CheckError(f"linha {line}: não está em UTF-8")
        else:
            raise CheckError(f"linha {line}: não reconheço o caractere {char!r}")

        value = text[pos:end]
        newlines = value.count("\n")
        if newlines:
            line += newlines
            line_start = pos + value.rfind("\n") + 1
        token = Token(kind, value, start_line, start_col, line, end - line_start)
        tokens.append(token)
        if kind == "newline":
            previous = None
        elif kind not in ("comment", "continuation"):
            previous = token
        pos = end
    return tokens


def _string_end(text: str, quote: re.Match, line: int) -> int:
    delimiter = quote.group(1)
    pos = quote.end()
    while pos < len(text):
        if text[pos] == "\\":
            pos += 2
        elif text.startswith(delimiter, pos):
            return pos + len(delimiter)
        else:
            pos += 1
    raise CheckError(f"linha {line}: texto entre aspas sem fechamento")


@dataclass(eq=False)
class Statement:
    """Uma instrução. Pode ocupar várias linhas e ter um bloco com outras instruções."""

    parent: Statement | None
    base_line: int  # linha cujo recuo serve de base para o bloco desta instrução
    tokens: list[Token] = field(default_factory=list)
    children: list[Statement] = field(default_factory=list)

    @property
    def line(self) -> int:
        return self.tokens[0].line

    @property
    def end_line(self) -> int:
        own = self.tokens[-1].end_line
        return max([own] + [child.end_line for child in self.children])

    def walk(self):
        for child in self.children:
            yield child
            yield from child.walk()


@dataclass
class _Context:
    """Bloco sendo lido: o arquivo ou o corpo de uma lambda dentro de parênteses."""

    owner: Statement | None = None
    header_line: int = 0  # linha do `func` da lambda
    base_indent: int = -1
    brackets: list[Token] = field(default_factory=list)
    current: Statement | None = None
    blocks: list[tuple[int, Statement | None]] = field(default_factory=list)
    last: Statement | None = None


class Script:
    """Um arquivo .gd lido e separado em instruções."""

    def __init__(self, text: str):
        self.has_bom = text.startswith("\ufeff")
        text = text.removeprefix("\ufeff")
        self.text = text
        self.lines = text.split("\n")
        self.tokens = tokenize(text)
        self.comments = [token for token in self.tokens if token.kind == "comment"]
        self.continuations = [token for token in self.tokens if token.kind == "continuation"]
        self.semicolons: list[Token] = []
        self.first_on_line: dict[int, Token] = {}
        self.string_lines: set[int] = set()  # linhas que começam no meio de um texto
        for token in self.tokens:
            if token.kind not in ("newline", "continuation"):
                self.first_on_line.setdefault(token.line, token)
                self.string_lines.update(range(token.line + 1, token.end_line + 1))
        self.root: list[Statement] = []
        self._read_statements()

    def indent_text(self, line: int) -> str:
        text = self.lines[line - 1]
        return text[: len(text) - len(text.lstrip(" \t"))]

    def indent_width(self, line: int) -> int:
        return len(self.indent_text(line).expandtabs(TAB_WIDTH))

    def indent_level(self, line: int) -> int | None:
        """Níveis de recuo da linha, ou None se o recuo não for só de tabs."""
        if line in self.string_lines or " " in self.indent_text(line):
            return None
        return len(self.indent_text(line))

    def is_blank(self, line: int) -> bool:
        return line not in self.string_lines and not self.lines[line - 1].strip()

    def is_comment_line(self, line: int) -> bool:
        first = self.first_on_line.get(line)
        return first is not None and first.kind == "comment" and line not in self.string_lines

    def all_statements(self):
        for statement in self.root:
            yield statement
            yield from statement.walk()

    def _read_statements(self) -> None:
        contexts = [_Context()]
        code = [token for token in self.tokens if token.kind not in ("comment", "continuation")]
        for index, token in enumerate(code):
            context = contexts[-1]
            if token.kind == "newline":
                if not context.brackets:
                    self._finish(context)
                elif self._opens_lambda_block(context, code, index):
                    header = self._lambda_start(context).line
                    contexts.append(_Context(context.current, header, self.indent_width(header)))
                continue

            while len(contexts) > 1 and self._leaves_lambda(context, token):
                self._finish(context)
                contexts.pop()
                context = contexts[-1]

            if token.text == ";" and not context.brackets:
                self.semicolons.append(token)
                self._finish(context)
                continue
            if context.current is None:
                self._start(context, token)
            context.current.tokens.append(token)
            if token.kind == "op" and token.text in OPENERS:
                context.brackets.append(token)
            elif token.kind == "op" and token.text in VALUE_ENDINGS:
                if not context.brackets or OPENERS[context.brackets[-1].text] != token.text:
                    raise CheckError(f"linha {token.line}: `{token.text}` sem abertura")
                context.brackets.pop()

        while contexts:
            context = contexts.pop()
            if context.brackets:
                opener = context.brackets[-1]
                raise CheckError(f"linha {opener.line}: `{opener.text}` sem fechamento")
            self._finish(context)

    def _start(self, context: _Context, token: Token) -> None:
        indent = self.indent_width(token.line)
        if not context.blocks:
            context.blocks = [(indent, context.owner)]
        elif context.last is not None and token.line != context.last.tokens[-1].end_line:
            if indent > context.blocks[-1][0]:
                context.blocks.append((indent, context.last))
            while len(context.blocks) > 1 and indent < context.blocks[-1][0]:
                context.blocks.pop()
        parent = context.blocks[-1][1]
        if parent is None:
            base_line = 0
        elif parent is context.owner:
            base_line = context.header_line
        else:
            base_line = parent.line
        statement = Statement(parent, base_line)
        (parent.children if parent else self.root).append(statement)
        context.current = statement

    @staticmethod
    def _finish(context: _Context) -> None:
        if context.current is not None:
            context.last = context.current
            context.current = None

    @staticmethod
    def _opens_lambda_block(context: _Context, code: list[Token], index: int) -> bool:
        if index == 0 or code[index - 1].text != ":" or context.current is None:
            return False
        return Script._lambda_start(context) is not None

    @staticmethod
    def _lambda_start(context: _Context) -> Token | None:
        """Acha o `func` cujo cabeçalho termina no último `:` lido."""
        depth = 0
        for token in reversed(context.current.tokens[:-1]):
            if token.kind == "op" and token.text in VALUE_ENDINGS:
                depth += 1
            elif token.kind == "op" and token.text in OPENERS:
                depth -= 1
                if depth < 0:
                    return None
            elif depth == 0 and token.text == "func":
                return token
            elif depth == 0 and token.text in (",", ":"):
                return None
        return None

    def _leaves_lambda(self, context: _Context, token: Token) -> bool:
        if context.brackets:
            return False
        if token.kind == "op" and token.text in VALUE_ENDINGS | {","}:
            return True
        starts_line = self.first_on_line.get(token.line) is token
        return starts_line and self.indent_width(token.line) <= context.base_indent


# --------------------------------------------------------------------------------------------------
# Estrutura das instruções: grupos entre parênteses, operadores e declarações
# --------------------------------------------------------------------------------------------------


@dataclass(eq=False)
class Group:
    """Trecho entre `()`, `[]` ou `{}` dentro de uma instrução."""

    kind: str  # call, params, group, array, index, dict, enum
    start: int
    end: int
    parent: Group | None
    tokens: list[Token]  # tokens da instrução inteira

    @property
    def opener(self) -> Token:
        return self.tokens[self.start]

    @property
    def closer(self) -> Token:
        return self.tokens[self.end]

    @property
    def is_single_line(self) -> bool:
        return self.opener.line == self.closer.line

    @property
    def is_empty(self) -> bool:
        return self.end == self.start + 1

    def direct_indexes(self) -> list[int]:
        """Posições dos tokens deste grupo, sem o conteúdo dos grupos internos."""
        return depth_zero_indexes(self.tokens, self.start + 1, self.end)

    def items(self) -> list[tuple[int, int]]:
        """Intervalos separados por vírgula. Um vazio no fim indica vírgula final."""
        commas = [i for i in self.direct_indexes() if self.tokens[i].text == ","]
        bounds = [self.start, *commas, self.end]
        return [(a + 1, b) for a, b in zip(bounds, bounds[1:])]


def depth_zero_indexes(tokens: list[Token], start: int, end: int) -> list[int]:
    result, depth = [], 0
    for i in range(start, end):
        token = tokens[i]
        if token.kind == "op" and token.text in VALUE_ENDINGS:
            depth -= 1
        if depth == 0:
            result.append(i)
        if token.kind == "op" and token.text in OPENERS:
            depth += 1
    return result


def read_groups(tokens: list[Token]) -> list[Group]:
    groups: list[Group] = []
    stack: list[Group] = []
    for i, token in enumerate(tokens):
        if token.kind != "op":
            continue
        if token.text in OPENERS:
            group = Group(_group_kind(tokens, i), i, i, stack[-1] if stack else None, tokens)
            groups.append(group)
            stack.append(group)
        elif token.text in VALUE_ENDINGS:
            stack.pop().end = i
    return groups


def _group_kind(tokens: list[Token], i: int) -> str:
    previous = tokens[i - 1] if i else None
    before = tokens[i - 2] if i > 1 else None
    opener = tokens[i].text
    if opener == "{":
        if previous and (previous.text == "enum" or (before and before.text == "enum")):
            return "enum"
        return "dict"
    if opener == "[":
        return "index" if previous and previous.is_value_end else "array"
    if previous is None:
        return "group"
    if previous.text == "func" or (before and before.text in ("func", "signal")):
        return "params"
    if previous.kind == "annotation" or previous.is_value_end:
        return "call"
    return "group"


PRECEDENCE = {
    "as": 2,
    "if": 3,
    "else": 3,
    "or": 4,
    "||": 4,
    "and": 5,
    "&&": 5,
    "not": 6,
    "!": 6,
    "in": 7,
    "==": 8,
    "!=": 8,
    "<": 8,
    ">": 8,
    "<=": 8,
    ">=": 8,
    "|": 9,
    "^": 10,
    "&": 11,
    "<<": 12,
    ">>": 12,
    "+": 13,
    "-": 13,
    "*": 14,
    "/": 14,
    "%": 14,
    "**": 17,
    "is": 18,
    "await": 19,
}
UNARY_PRECEDENCE = {"-": 15, "+": 15, "~": 16, "not": 6, "!": 6, "await": 19}
TERNARY_PRECEDENCE = PRECEDENCE["if"]
POSTFIX_PRECEDENCE = 100
ASSIGNMENTS = set("= := += -= *= /= %= **= <<= >>= &= |= ^=".split())
BOOLEAN_OPERATORS = {"and", "or", "not", "&&", "||", "!"}


@dataclass
class Operator:
    precedence: int
    is_unary: bool


def operator_at(tokens: list[Token], i: int) -> Operator | None:
    """O operador de expressão nesta posição. Palavras de instrução, como o `if`, não contam."""
    if not 0 <= i < len(tokens):
        return None
    token = tokens[i]
    if token.text not in PRECEDENCE or token.kind not in ("op", "name"):
        return None
    after_value = i > 0 and tokens[i - 1].is_value_end
    if token.text == "in" and _is_loop_in(tokens, i):
        return None
    if token.text == "not" and i > 0 and tokens[i - 1].text == "is":
        return Operator(PRECEDENCE["is"], False)
    if token.text == "not" and after_value:
        return Operator(PRECEDENCE["in"], False)
    if after_value:
        return Operator(PRECEDENCE[token.text], False)
    if token.text == "in" and i > 0 and tokens[i - 1].text == "not":
        return Operator(PRECEDENCE["in"], False)
    if token.text in UNARY_PRECEDENCE:
        return Operator(UNARY_PRECEDENCE[token.text], True)
    return None


def _is_loop_in(tokens: list[Token], i: int) -> bool:
    return tokens[0].text == "for" and all(token.text != "in" for token in tokens[:i])


def is_boolean_operator(tokens: list[Token], i: int) -> bool:
    if tokens[i].text not in BOOLEAN_OPERATORS or tokens[i].kind not in ("op", "name"):
        return False
    if tokens[i].text != "not":
        return True
    return i == 0 or not (tokens[i - 1].is_value_end or tokens[i - 1].text == "is")


@dataclass(eq=False)
class Declaration:
    """O que uma instrução declara. `kind` vazio indica uma instrução comum."""

    statement: Statement
    kind: str = ""  # tool, icon, class_name, extends, signal, enum, const, var, func, class
    name: Token | None = None
    is_static: bool = False
    annotations: list[Token] = field(default_factory=list)
    first_line: int = 0
    keyword_index: int = 0

    @property
    def line(self) -> int:
        return self.name.line if self.name else self.statement.line

    @property
    def is_export(self) -> bool:
        return any(a.text.startswith("@export") for a in self.annotations)

    @property
    def is_onready(self) -> bool:
        return any(a.text == "@onready" for a in self.annotations)


NAMED_KEYWORDS = {"class_name", "signal", "enum", "const", "var", "func", "class"}


def read_declarations(statements: list[Statement]) -> list[Declaration]:
    """Lê as declarações de um bloco e junta a cada uma as anotações das linhas de cima."""
    declarations: list[Declaration] = []
    pending: list[Token] = []
    pending_line = 0
    for statement in statements:
        tokens = statement.tokens
        i, own = 0, []
        while i < len(tokens) and tokens[i].kind == "annotation":
            own.append(tokens[i])
            i += 1
            if i < len(tokens) and tokens[i].text == "(":
                depth = 0
                while i < len(tokens):
                    depth += (tokens[i].text in OPENERS) - (tokens[i].text in VALUE_ENDINGS)
                    i += 1
                    if depth == 0:
                        break
        declaration = Declaration(statement, first_line=pending_line or statement.line)
        if i == len(tokens):
            if own[0].text in STANDALONE_ANNOTATIONS:
                declaration.kind = own[0].text.lstrip("@")
                declaration.annotations = own
                declarations.append(declaration)
            else:
                pending += own
                pending_line = pending_line or statement.line
            continue
        declaration.annotations = pending + own
        pending, pending_line = [], 0
        if tokens[i].text == "static":
            declaration.is_static = True
            i += 1
        declaration.keyword_index = i
        keyword = tokens[i].text if i < len(tokens) else ""
        if keyword == "extends":
            declaration.kind = keyword
        elif keyword in NAMED_KEYWORDS:
            declaration.kind = keyword
            if i + 1 < len(tokens) and tokens[i + 1].kind == "name":
                declaration.name = tokens[i + 1]
        declarations.append(declaration)
    return declarations


def read_declaration(statement: Statement) -> Declaration | None:
    """Lê uma instrução sozinha. None se ela só tiver anotações."""
    declarations = read_declarations([statement])
    return declarations[0] if declarations else None


@dataclass
class Variable:
    """Uma variável, constante ou parâmetro: nome, tipo e valor."""

    name: Token
    colon: Token | None = None
    type_tokens: list[Token] = field(default_factory=list)
    assignment: Token | None = None
    value: list[Token] = field(default_factory=list)


def read_variable(tokens: list[Token], start: int, end: int) -> Variable:
    """Lê `nome: Tipo = valor` a partir da posição do nome."""
    variable = Variable(tokens[start])
    indexes = depth_zero_indexes(tokens, start + 1, end)
    assignment = next((i for i in indexes if tokens[i].text in ("=", ":=")), None)
    colons = [i for i in indexes if tokens[i].text == ":"]
    if colons and colons[0] == start + 1 and (assignment is None or colons[0] < assignment):
        type_end = assignment if assignment is not None else end
        if assignment is None and len(colons) > 1:
            type_end = colons[1]
        if type_end > colons[0] + 1:
            variable.colon = tokens[colons[0]]
            variable.type_tokens = tokens[colons[0] + 1 : type_end]
    if assignment is not None:
        variable.assignment = tokens[assignment]
        value_end = end
        for i in depth_zero_indexes(tokens, assignment + 1, end):
            if tokens[i].text == "func":
                break
            if tokens[i].text == ":":
                value_end = i
                break
        variable.value = tokens[assignment + 1 : value_end]
    return variable


def parameters(group: Group) -> list[Variable]:
    result = []
    for start, end in group.items():
        if start < end and group.tokens[start].text == "...":
            start += 1
        if start < end and group.tokens[start].kind == "name":
            result.append(read_variable(group.tokens, start, end))
    return result


# --------------------------------------------------------------------------------------------------
# Resultados das regras e mudanças da branch
# --------------------------------------------------------------------------------------------------


@dataclass
class Finding:
    line: int
    level: str
    message: str
    section: str
    rule: str
    # Linhas que também contam como lugar do problema, além de `line`.
    span: tuple[int, int] | None = None


@dataclass
class Change:
    path: str
    old_path: str | None  # None para arquivo novo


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


def keep_from_branch(
    findings: list[Finding], old_findings: list[Finding], changes: LineChanges
) -> list[Finding]:
    """Deixa só o que está numa modificação da branch ou não existia antes dela."""
    before = {(finding.rule, finding.line) for finding in old_findings}
    return [
        finding
        for finding in findings
        if changes.touches(finding)
        or (finding.rule, changes.old_line.get(finding.line)) not in before
    ]


class Repository:
    """Acesso ao git a partir da pasta do projeto Godot."""

    def __init__(self, root: Path):
        self.root = root

    def _run(self, *arguments: str) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(["git", "-C", str(self.root), *arguments], capture_output=True)
        except FileNotFoundError:
            raise CheckError("não encontrei o git") from None

    def _output(self, *arguments: str) -> bytes:
        result = self._run(*arguments)
        if result.returncode:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise CheckError(f"o comando `git {' '.join(arguments)}` falhou: {detail}")
        return result.stdout

    def _paths(self, *arguments: str) -> list[str]:
        output = self._output(*arguments).decode("utf-8", "surrogateescape")
        return [path for path in output.split("\0") if path]

    def default_base(self) -> str:
        result = self._run("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        if result.returncode:
            raise CheckError(
                "não encontrei a branch padrão do remoto (origin/HEAD); "
                "informe a branch de comparação com --base"
            )
        return result.stdout.decode("utf-8").strip()

    def starting_point(self, base: str) -> str:
        """O commit em que a branch atual saiu da branch de comparação."""
        if self._run("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode:
            raise CheckError(f"não encontrei a branch de comparação `{base}`")
        result = self._run("merge-base", base, "HEAD")
        if result.returncode:
            raise CheckError(f"a branch atual não tem commits em comum com `{base}`")
        return result.stdout.decode("ascii").strip()

    def files(self) -> list[str]:
        paths = self._paths("ls-files", "-z", "--cached", "--others", "--exclude-standard")
        return sorted({path for path in paths if (self.root / path).is_file()})

    def files_at(self, commit: str) -> list[str]:
        """Os arquivos do projeto naquele commit."""
        return self._paths("ls-tree", "-r", "-z", "--name-only", commit)

    def old_text(self, commit: str, path: str) -> str:
        return self._output("show", f"{commit}:./{path}").decode("utf-8", "surrogateescape")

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
        new_lines = read_text(self.root, path).split("\n")
        for old_path in deleted:
            if old_path.endswith(".gd"):
                old_lines = self.old_text(commit, old_path).split("\n")
                if difflib.SequenceMatcher(None, old_lines, new_lines).ratio() >= 0.5:
                    return old_path
        return None


# --------------------------------------------------------------------------------------------------
# Arquivos do projeto
# --------------------------------------------------------------------------------------------------


def read_text(root: Path, path: str) -> str:
    try:
        content = (root / path).read_bytes()
    except OSError as error:
        raise CheckError(f"não consegui ler {path}: {error.strerror}") from None
    return content.decode("utf-8", "surrogateescape")


def read_script(path: str, text: str) -> Script:
    try:
        return Script(text)
    except CheckError as error:
        raise CheckError(f"não consegui ler {path}, {error}") from None


def names_in(path: str, text: str) -> set[str]:
    """Nomes que aparecem num arquivo, inclusive dentro de textos, mas não em comentários."""
    if not path.endswith(".gd"):
        return set(re.findall(r"\w+", text))
    try:
        tokens = tokenize(text.removeprefix("\ufeff"))
    except CheckError as error:
        raise CheckError(f"não consegui ler {path}, {error}") from None
    return {
        word
        for token in tokens
        if token.kind in ("name", "string", "path")
        for word in re.findall(r"\w+", token.text)
    }


def find_project_root(start: Path) -> Path:
    for folder in (start, *start.parents):
        if (folder / "project.godot").is_file():
            return folder
    raise CheckError(f"não encontrei um project.godot em {start} nem nas pastas acima")


def godot_version(root: Path) -> tuple[int, int] | None:
    text = read_text(root, "project.godot")
    match = re.search(r"^config/features=PackedStringArray\((.*?)\)", text, re.M | re.S)
    version = match and re.search(r'"(\d+)\.(\d+)', match.group(1))
    return (int(version.group(1)), int(version.group(2))) if version else None


def script_uids(root: Path, paths: list[str]) -> dict[str, str]:
    """Caminho do script de cada `uid://`."""
    return {
        read_text(root, path).strip(): path.removesuffix(".uid")
        for path in paths
        if path.endswith((".gd.uid", ".cs.uid"))
    }


def is_code(path: str) -> bool:
    return path.endswith((".gd", ".tscn"))


def compare(old_text: str, new_text: str) -> LineChanges:
    return LineChanges(old_text.split("\n"), new_text.split("\n"))


@dataclass
class Project:
    """O que as regras precisam saber sobre os outros arquivos do projeto."""

    words: dict[str, set[str]]  # caminho -> nomes que aparecem no arquivo
    script_uids: dict[str, str]  # uid:// -> caminho do script
    texts: dict[str, str]  # caminho -> conteúdo de cada arquivo .gd

    def __post_init__(self) -> None:
        self._scripts: dict[str, Script | None] = {}
        self.class_paths = {
            name: path
            for path, text in self.texts.items()
            for name in re.findall(r"^(?:@.*[ \t])?class_name[ \t]+(\w+)", text, re.M)
        }

    def is_used_outside(self, name: str, path: str) -> bool:
        return any(name in words for other, words in self.words.items() if other != path)

    def inherited_methods(self, path: str, owner: Declaration | None) -> set[str]:
        """Métodos que a classe herda de outros scripts do projeto."""
        script = self.script(path)
        if script is None:
            return set()
        methods: set[str] = set()
        seen = set()
        statements = [owner.statement, *owner.statement.children[:1]] if owner else script.root
        while (parent := self.parent(path, statements)) is not None:
            path, body, statements = parent
            if id(body) in seen:
                break
            seen.add(id(body))
            methods |= {
                m.name.text
                for m in read_declarations(body)
                if m.kind == "func" and m.name and not m.is_static
            }
        return methods

    def script(self, path: str) -> Script | None:
        if path not in self._scripts:
            try:
                self._scripts[path] = Script(self.texts[path]) if path in self.texts else None
            except CheckError:
                self._scripts[path] = None
        return self._scripts[path]

    def parent(
        self, path: str, statements: list[Statement]
    ) -> tuple[str, list[Statement], list[Statement]] | None:
        """Caminho, corpo e instruções com o `extends` da classe de cima, se for do projeto."""
        reference = self._extends_token(statements)
        if reference is None:
            return None
        if reference.kind == "name":
            script = self.script(path)
            for member in read_declarations(script.root) if script else []:
                if member.kind == "class" and member.name and member.name.text == reference.text:
                    body = member.statement.children
                    return path, body, [member.statement, *body[:1]]
            target = self.class_paths.get(reference.text)
        else:
            target = self._script_path(reference.text.strip("\"'"), path)
        script = self.script(target) if target else None
        return (target, script.root, script.root) if script else None

    @staticmethod
    def _extends_token(statements: list[Statement]) -> Token | None:
        """O nome ou o caminho depois do `extends`. None para um nome composto, como `Foo.Bar`."""
        for statement in statements:
            tokens = statement.tokens
            for i, token in enumerate(tokens[:-1]):
                if token.kind == "name" and token.text == "extends":
                    is_compound = i + 2 < len(tokens) and tokens[i + 2].text == "."
                    return None if is_compound else tokens[i + 1]
            declaration = read_declaration(statement)
            if declaration and declaration.kind in NAMED_KEYWORDS - {"class_name", "class"}:
                return None
        return None

    def _script_path(self, reference: str, path: str) -> str | None:
        if reference.startswith("uid://"):
            return self.script_uids.get(reference)
        if reference.startswith("res://"):
            return reference.removeprefix("res://")
        return posixpath.normpath(posixpath.join(posixpath.dirname(path), reference))


# --------------------------------------------------------------------------------------------------
# Execução e saída
# --------------------------------------------------------------------------------------------------


def markdown_link(text: str, target: str) -> str:
    return f"[{text}]({quote(target, safe='/:#')})"


def print_results(
    root: Path,
    results: list[tuple[str, Finding]],
    max_results: int,
    header: str = "",
    detail: Callable[[Finding], str] | None = None,
) -> None:
    """Mostra os resultados em markdown. `detail` dá uma linha a mais para cada um."""
    levels = {}
    for path, finding in results:
        # O caminho parte da pasta atual para o link abrir a partir dela.
        file = Path(os.path.relpath(root / path)).as_posix()
        if finding.line:
            place = markdown_link(f"{file}:{finding.line}", f"{file}#L{finding.line}")
        else:
            place = markdown_link(file, file)
        text = (
            f"{place}\n"
            f"   - {finding.level}: {finding.message} [{finding.section}: {finding.rule}]\n"
        )
        if detail:
            text += f"   - {detail(finding)}\n"
        levels.setdefault(text, finding.level)
    shown = list(levels.items())[:max_results]
    counts = {REQUIRED: 0, RECOMMENDED: 0, REVIEW: 0}
    if shown and header:
        print(f"{header}\n")
    for number, (text, level) in enumerate(shown, 1):
        counts[level] += 1
        print(f"{number}. {text}")
    print(", ".join(f"{count} {level}" for level, count in counts.items()))
    if len(shown) < len(levels):
        print(
            f"\naviso: há mais resultados além destes {max_results}; "
            "resolva estes e rode de novo para ver os próximos"
        )
    if max_results > MAX_RESULTS:
        print(
            f"\naviso: acima de {MAX_RESULTS} resultados por vez, a revisão pode ter mais erros"
        )


def run(
    check_branch: Callable[[Path, str | None, int], list[tuple[str, Finding]]],
    description: str,
    max_results: int,
    epilog: str = "",
) -> int:
    """Lê os argumentos, roda a conferência e devolve o código de saída."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=description, epilog=epilog)
    parser.add_argument("--base", help="branch de comparação; sem ela, a padrão do remoto")
    parser.add_argument(
        "--max-results",
        type=int,
        default=max_results,
        help="máximo de resultados mostrados; o padrão é %(default)s",
    )
    arguments = parser.parse_args()
    try:
        if arguments.max_results < 1:
            raise CheckError("o --max-results precisa ser 1 ou mais")
        root = find_project_root(Path.cwd())
        results = check_branch(root, arguments.base, arguments.max_results)
    except CheckError as error:
        print(f"erro: {error}", file=sys.stderr)
        return 2
    except Exception as error:
        traceback.print_exc()
        print(f"erro: falha inesperada no script: {error!r}", file=sys.stderr)
        return 2
    return 1 if any(finding.level == REQUIRED for _, finding in results) else 0
