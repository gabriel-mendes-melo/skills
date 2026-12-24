#!/usr/bin/env python3
"""Confere se as mudanças da branch seguem o GDScript style guide do Godot.

Guia: https://docs.godotengine.org/en/4.8/tutorials/scripting/gdscript/gdscript_styleguide.html
Versão do guia: 4.8

Uso, dentro da pasta de um projeto Godot:
    python gdscript_styleguide_diff_check.py                  compara com a branch padrão do remoto
    python gdscript_styleguide_diff_check.py --base develop   compara com a branch informada

Resultados:
    obrigatório  quebra uma ordem do guia
    recomendado  não segue uma sugestão do guia
    a revisar    a regra não se resolve só pelos símbolos do código

O caminho do guia aparece uma vez, antes dos resultados. Cada resultado traz um número, o lugar no
código, o problema com `[seção do guia: nome da regra]` e a linha do guia que dá a regra ou o
exemplo. Para desligar uma regra, troque o `True` dela por `False` no índice `RULES`, logo abaixo.

Código de saída: 0 sem nenhum obrigatório, 1 com algum obrigatório, 2 quando o script falha.
"""

from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    sys.exit("erro: este script precisa do Python 3.11 ou mais novo")

import argparse
import difflib
import os
import posixpath
import re
import subprocess
import traceback
from dataclasses import dataclass, field
from pathlib import Path

GUIDE_VERSION = (4, 8)
GUIDE_PATH = (
    Path(__file__).resolve().parent.parent
    / "styleguide"
    / f"{GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}.rst"
)
GUIDE_URL = (
    "https://docs.godotengine.org/en/4.8/tutorials/scripting/gdscript/gdscript_styleguide.html"
)

# Índice das regras, por seção do guia. `True` confere, `False` não confere.
RULES = {
    # Encoding and special characters
    "line-ending": True,  # quebras de linha em LF
    "end-of-file": True,  # uma quebra de linha no fim do arquivo
    "encoding": True,  # arquivo em UTF-8
    "byte-order-mark": True,  # UTF-8 sem BOM
    "tabs": True,  # indentação com tabs
    # Indentation
    "block-indentation": True,  # um nível a mais por bloco
    "continuation-indentation": True,  # níveis nas linhas de continuação
    # Trailing comma
    "missing-comma": True,  # vírgula final em lista de várias linhas
    "extra-comma": True,  # sem vírgula final em lista de uma linha
    # Blank lines
    "blank-lines": True,  # duas linhas em volta de funções e classes
    "blank-lines-inside": True,  # só uma linha entre as seções da função
    "logical-sections": True,  # função longa sem nenhuma linha em branco
    # Line length
    "line-length": True,  # menos de 100 caracteres
    "line-length-soft": True,  # menos de 80 caracteres
    # One statement per line
    "one-statement": True,  # uma instrução por linha
    # Format multiline statements for readability
    "backslash": True,  # parênteses em vez de `\` para quebrar a linha
    "nested-ternary": True,  # ternário dentro de ternário em várias linhas
    "operator-at-line-end": True,  # `and` e `or` no começo da linha
    "else-at-line-end": True,  # `else` do ternário no começo da linha
    # Avoid unnecessary parentheses
    "parentheses": True,  # sem parênteses desnecessários
    # Boolean operators
    "boolean-operator": True,  # `and`, `or` e `not` em vez de `&&`, `||` e `!`
    # Comment spacing
    "comment-space": True,  # espaço depois do `##`
    "comment-content": True,  # espaço depois do `#` em texto, mas não em código
    "region-space": True,  # `#region` e `#endregion` sem espaço
    "inline-comment": True,  # comentário longo em linha própria
    # Whitespace
    "operator-spaces": True,  # um espaço em volta de operadores
    "comma-spaces": True,  # um espaço depois da vírgula
    "extra-spaces": True,  # chamadas e `[]` sem espaços extras
    "dict-spaces": True,  # `{ a = 1 }` com espaços por dentro
    "vertical-alignment": True,  # sem espaços para alinhar na vertical
    "array-spaces": True,  # `[1, 2]` sem espaços por dentro
    "declaration-spaces": True,  # função e sinal sem espaços nos parênteses
    "group-spaces": True,  # `(a + b)` sem espaços por dentro
    "block-colon-spaces": True,  # `if a:` sem espaço antes do `:`
    "dict-colon-spaces": True,  # `{ "a": 1 }` com espaço só depois do `:`
    # Quotes
    "quotes": True,  # aspas duplas
    "escaped-quotes": True,  # aspas simples quando evitam escapes
    # Numbers
    "omitted-zero": True,  # zero antes e depois do ponto
    "hexadecimal-case": True,  # hexadecimal em minúsculas
    "missing-separator": True,  # `_` em número grande
    "extra-separator": True,  # número pequeno sem `_`
    # File names
    "file-name": True,  # arquivo em snake_case
    "file-class-name": True,  # arquivo com o nome da classe
    # Classes and nodes
    "class-name": True,  # classe em PascalCase
    "node-name": True,  # nó em PascalCase
    "acronym": True,  # nome todo em maiúsculas é sigla?
    # Functions and variables
    "function-name": True,  # função em snake_case
    "variable-name": True,  # variável em snake_case
    "private-name": True,  # `_` em nome de uso interno
    "virtual-name": True,  # `_` em método que deve ser sobrescrito
    # Signals
    "signal-name": True,  # sinal em snake_case
    "signal-tense": True,  # sinal no passado
    # Constants and enums
    "constant-name": True,  # constante em CONSTANT_CASE
    "enum-name": True,  # enum em PascalCase
    "enum-item-name": True,  # item de enum em CONSTANT_CASE
    "enum-singular": True,  # nome de enum no singular
    "enum-items": True,  # um item de enum por linha
    # Code order
    "order-list": True,  # ordem que só está na lista numerada do guia
    "public-first": True,  # públicos antes de privados em cada grupo
    "static-unload-order": True,  # `@static_unload` antes do `class_name`
    # Class declaration
    "tool-line": True,  # `@tool` na primeira linha
    "header-order": True,  # ordem de `@tool`, `@icon`, `class_name` e `extends`
    "header-same-line": True,  # `class_name` e `extends` em linhas separadas
    "header-doc": True,  # documentação da classe depois do `extends`
    "inner-class-line": True,  # classe interna declarada numa linha só
    # Signals and properties, Methods and static functions
    "order": True,  # ordem que o texto do guia manda
    "order-unclear": True,  # método que talvez seja do Godot fora da ordem
    # Member variables
    "member-variable": True,  # variável da classe usada num método só
    # Local variables
    "local-variable": True,  # variável local perto do primeiro uso
    # Declared types
    "type-spaces": True,  # espaços em `nome: Tipo`
    # Inferred types
    "ambiguous-type": True,  # tipo declarado quando não aparece no valor
    "redundant-type": True,  # `:=` quando o tipo já aparece no valor
    "unclear-type": True,  # `:=` com valor que talvez não mostre o tipo
}

# Trecho do guia que dá a regra ou, se ele só mostra a forma, o exemplo dela. O script procura o
# trecho no arquivo do guia para mostrar a linha. Se ele se repete, vale a primeira.
GUIDE_QUOTES = {
    "line-ending": "* Use line feed (**LF**) characters",
    "end-of-file": "* Use one line feed character at the end",
    "encoding": "* Use **UTF-8** encoding without",
    "byte-order-mark": "* Use **UTF-8** encoding without",
    "tabs": "* Use **Tabs** instead of spaces",
    "block-indentation": "Each indent level should be one greater",
    "continuation-indentation": "Use 2 indent levels to distinguish continuation lines",
    "missing-comma": "Use a trailing comma on the last line",
    "extra-comma": "Trailing commas are unnecessary in single-line lists",
    "blank-lines": "Surround functions and class definitions with two blank lines",
    "blank-lines-inside": "Use one blank line inside functions",
    "logical-sections": "Use one blank line inside functions",
    "line-length": "Keep individual lines of code under 100 characters",
    "line-length-soft": "try to keep lines under 80 characters",
    "one-statement": "Avoid combining multiple statements on a single line",
    "backslash": "Parentheses are favored in this style guide",
    "nested-ternary": "or nested ternary expressions,",
    "operator-at-line-end": "When wrapping a conditional expression over multiple lines",
    "else-at-line-end": 'else "southeast" if angle_degrees <= 180',
    "parentheses": "Avoid parentheses in expressions and conditional statements",
    "boolean-operator": "Prefer the plain English versions of boolean operators",
    "comment-space": "Regular comments (``#``) and documentation comments",
    "comment-content": "Regular comments (``#``) and documentation comments",
    "region-space": "(``#region``/``#endregion``) must follow",
    "inline-comment": "Prefer writing comments on their own line",
    "operator-spaces": "Always use one space around operators",
    "comma-spaces": "Always use one space around operators",
    "extra-spaces": "in dictionary references and function calls",
    "dict-spaces": "single-line dictionary declarations, where a space",
    "vertical-alignment": "Don't use spaces to align expressions vertically",
    "array-spaces": "my_array = [4, 5, 6]",
    "declaration-spaces": "func heal(amount):",
    "group-spaces": "if (foo and bar) or not baz:",
    "block-colon-spaces": "if is_colliding():",
    "dict-colon-spaces": '"Name": "Bob",',
    "quotes": "Use double quotes unless single quotes",
    "escaped-quotes": "# Use single quotes as an exception to the rule",
    "omitted-zero": "Don't omit the leading or trailing zero",
    "hexadecimal-case": "Use lowercase for letters in hexadecimal numbers",
    "missing-separator": "Take advantage of GDScript's underscores",
    "extra-separator": "# Numbers lower than 1000000",
    "file-name": "Use snake_case for file names.",
    "file-class-name": "Use snake_case for file names.",
    "class-name": "Use PascalCase for class and node names",
    "node-name": "Use PascalCase for class and node names",
    "acronym": "Use PascalCase for class and node names",
    "function-name": "to name functions and variables",
    "variable-name": "to name functions and variables",
    "private-name": "to virtual methods/functions the user must",
    "virtual-name": "to virtual methods/functions the user must",
    "signal-name": "| Signals       | snake_case",
    "signal-tense": "Use the past tense to name signals",
    "constant-name": "Write constants with CONSTANT",
    "enum-name": "Use PascalCase for enum *names*",
    "enum-item-name": "Use PascalCase for enum *names*",
    "enum-singular": "Use PascalCase for enum *names*",
    "enum-items": "Write enums with each item on its own line",
    "order-list": "We suggest to organize GDScript code this way",
    "public-first": "And put the class methods and variables in the following order",
    "static-unload-order": "01. @tool, @icon, @static_unload",
    "tool-line": "place the ``@tool`` annotation on the",
    "header-order": "Follow with the optional ``@icon`` then the ``class_name``",
    "header-same-line": "class_name MyNode",
    "header-doc": "Following that, you should have the class's optional",
    "inner-class-line": "For inner classes, use single-line declarations",
    "order": "After the class's properties come the methods",
    "order-unclear": "Other built-in virtual callbacks, like",
    "member-variable": "Don't declare member variables if they are only used locally",
    "local-variable": "Declare local variables as close as possible",
    "type-spaces": "To declare a variable's type, use",
    "ambiguous-type": "otherwise prefer writing the type explicitly",
    "redundant-type": "Prefer ``:=`` when the type is written",
    "unclear-type": "Include the type hint when the type is ambiguous",
}
# A ordem das propriedades e a dos métodos são a mesma regra, em seções diferentes do guia.
PROPERTIES_ORDER_QUOTE = "Write signal declarations, followed by properties"

REQUIRED = "obrigatório"
RECOMMENDED = "recomendado"
REVIEW = "a revisar"

TAB_WIDTH = 4
HARD_LINE_LIMIT = 100
# "If you can, try to keep lines under 80 characters" (seção Line length do guia).
# Vale também para a linha com comentário ao lado do código: a seção Comment spacing só aceita ali
# comentários curtos, e o exemplo ruim dela é um que deixa a linha longa demais (95 caracteres).
SOFT_LINE_LIMIT = 80
LARGE_NUMBER_DIGITS = 7
# Nos exemplos do guia, a maior função sem linha em branco tem 4 instruções.
LOGICAL_SECTIONS_MIN_STATEMENTS = 5

GODOT_FILE_SUFFIXES = {".gd", ".tscn", ".tres", ".gdshader"}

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
# Regras para arquivos .gd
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
class Project:
    """O que as regras precisam saber sobre os outros arquivos do projeto."""

    words: dict[str, set[str]]  # caminho -> nomes que aparecem no arquivo
    script_uids: dict[str, str]  # uid:// -> caminho do script
    texts: dict[str, str]  # caminho -> conteúdo de cada arquivo .gd

    def __post_init__(self) -> None:
        self._scripts: dict[str, Script | None] = {}
        self._class_paths = {
            name: path
            for path, text in self.texts.items()
            for name in re.findall(r"^(?:@.*[ \t])?class_name[ \t]+(\w+)", text, re.M)
        }

    def is_used_outside(self, name: str, path: str) -> bool:
        return any(name in words for other, words in self.words.items() if other != path)

    def inherited_methods(self, path: str, owner: Declaration | None) -> set[str]:
        """Métodos que a classe herda de outros scripts do projeto."""
        script = self._script(path)
        if script is None:
            return set()
        methods: set[str] = set()
        seen = set()
        statements = [owner.statement, *owner.statement.children[:1]] if owner else script.root
        while (parent := self._parent(path, statements)) is not None:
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

    def _script(self, path: str) -> Script | None:
        if path not in self._scripts:
            try:
                self._scripts[path] = Script(self.texts[path]) if path in self.texts else None
            except CheckError:
                self._scripts[path] = None
        return self._scripts[path]

    def _parent(
        self, path: str, statements: list[Statement]
    ) -> tuple[str, list[Statement], list[Statement]] | None:
        """Caminho, corpo e instruções com o `extends` da classe de cima, se for do projeto."""
        reference = self._extends_token(statements)
        if reference is None:
            return None
        if reference.kind == "name":
            script = self._script(path)
            for member in read_declarations(script.root) if script else []:
                if member.kind == "class" and member.name and member.name.text == reference.text:
                    body = member.statement.children
                    return path, body, [member.statement, *body[:1]]
            target = self._class_paths.get(reference.text)
        else:
            target = self._script_path(reference.text.strip("\"'"), path)
        script = self._script(target) if target else None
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


SNAKE_RE = re.compile(r"_?[a-z][a-z0-9_]*|_")
PASCAL_RE = re.compile(r"_?[A-Z][A-Za-z0-9]*")
CONSTANT_RE = re.compile(r"_?[A-Z][A-Z0-9_]*")
FILE_NAME_RE = re.compile(r"[a-z0-9_]+")
BUILTIN_VALUE_TYPES = set(
    """
    Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i Rect2 Rect2i Transform2D Transform3D Plane
    Quaternion AABB Basis Projection Color
    """.split()
)

FUNCTIONS_SECTION = "Functions and variables"
ENUMS_SECTION = "Constants and enums"
NAME_SECTIONS = {
    "class-name": "Classes and nodes",
    "function-name": FUNCTIONS_SECTION,
    "variable-name": FUNCTIONS_SECTION,
    "signal-name": "Signals",
    "constant-name": ENUMS_SECTION,
    "enum-name": ENUMS_SECTION,
    "enum-item-name": ENUMS_SECTION,
}
PROPERTIES_SECTION = "Signals and properties"
METHODS_SECTION = "Methods and static functions"

# Posição de cada tipo de declaração na ordem que o texto do guia manda.
ORDER = {
    "signal": (1, "sinais"),
    "enum": (2, "enums"),
    "const": (3, "constantes"),
    "export": (4, "variáveis `@export`"),
    "public_var": (5, "variáveis públicas"),
    "private_var": (6, "variáveis privadas"),
    "onready": (7, "variáveis `@onready`"),
    "init": (8, "`_init`"),
    "ready": (9, "`_ready`"),
    "virtual": (10, "métodos do Godot"),
    "overridden_func": (10.5, "métodos sobrescritos"),
    "public_func": (11, "métodos públicos"),
    "private_func": (12, "métodos privados"),
}
SPACING_RULES = {
    "operator-spaces",
    "comma-spaces",
    "dict-spaces",
    "array-spaces",
    "declaration-spaces",
    "group-spaces",
    "extra-spaces",
    "type-spaces",
}
HEADER_ORDER = ["tool", "icon", "class_name", "extends"]


def plural(count: int, singular: str, many: str) -> str:
    return f"{count} {singular if count == 1 else many}"


class ScriptChecker:
    """Aplica as regras do guia a um arquivo .gd."""

    def __init__(self, path: str, script: Script, project: Project):
        self.path = path
        self.script = script
        self.project = project
        self.findings: list[Finding] = []
        self.statements = list(script.all_statements())
        self.groups = {id(s): read_groups(s.tokens) for s in self.statements}
        self.all_groups = [group for s in self.statements for group in self.groups[id(s)]]
        self.declared = {id(s): read_declaration(s) for s in self.statements}
        self.members = read_declarations(script.root)
        self._declares_name = any(
            variable.name.text == "name" for s in self.statements for variable in self._variables(s)
        )

    def check(self) -> list[Finding]:
        self._check_file_format()
        self._check_line_length()
        self._check_block_indentation()
        self._check_continuation_indentation()
        self._check_trailing_commas()
        self._check_one_statement_per_line()
        self._check_wrapping()
        self._check_parentheses()
        self._check_boolean_operators()
        self._check_comments()
        self._check_whitespace()
        self._check_quotes()
        self._check_numbers()
        self._check_names()
        self._check_enum_items()
        self._check_types()
        self._check_header()
        self._check_scope(self.members, None)
        return self.findings

    def add(
        self,
        line: int,
        level: str,
        message: str,
        section: str,
        rule: str,
        span: tuple[int, int] | None = None,
    ) -> None:
        if RULES[rule]:
            self.findings.append(Finding(line, level, message, section, rule, span))

    # Arquivo e linhas

    def _check_file_format(self) -> None:
        section = "Encoding and special characters"
        text, lines = self.script.text, self.script.lines
        if self.script.has_bom:
            message = "UTF-8 sem byte order mark (BOM), aqui há um"
            self.add(1, REQUIRED, message, section, "byte-order-mark")
        for number, line in enumerate(lines, 1):
            if NOT_UTF8_RE.search(line):
                message = "arquivo em UTF-8, aqui há caracteres em outra codificação"
                self.add(number, REQUIRED, message, section, "encoding")
        carriage_lines = [i for i, line in enumerate(lines, 1) if "\r" in line]
        if carriage_lines:
            count = plural(len(carriage_lines), "linha", "linhas")
            message = f"quebras de linha em LF, aqui há CR em {count}"
            self.add(carriage_lines[0], REQUIRED, message, section, "line-ending")

        content = text.replace("\r", "")
        if content.strip():
            trailing = len(content) - len(content.rstrip("\n"))
            if trailing != 1:
                last = len(lines) if trailing == 0 else len(lines) - trailing
                found = "não há nenhuma" if trailing == 0 else f"há {trailing}"
                message = f"uma quebra de linha no fim do arquivo, aqui {found}"
                self.add(last, REQUIRED, message, section, "end-of-file", (last, len(lines)))

        for number, line in enumerate(lines, 1):
            blank = not line.strip()
            if not blank and number not in self.script.string_lines:
                if " " in self.script.indent_text(number):
                    message = "indentação com tabs, aqui há espaços"
                    self.add(number, REQUIRED, message, section, "tabs")

    def _check_line_length(self) -> None:
        for number in range(1, len(self.script.lines) + 1):
            width = self._line_width(number)
            if width >= HARD_LINE_LIMIT:
                message = f"menos de {HARD_LINE_LIMIT} caracteres, aqui há {width}"
                self.add(number, REQUIRED, message, "Line length", "line-length")
            elif width >= SOFT_LINE_LIMIT and not self.script.is_comment_line(number):
                # O guia tem comentários de 83 e 85 caracteres em exemplos corretos.
                message = f"menos de {SOFT_LINE_LIMIT} caracteres, aqui há {width}"
                self.add(number, RECOMMENDED, message, "Line length", "line-length-soft")

    def _line_width(self, number: int) -> int:
        return len(self.script.lines[number - 1].rstrip("\r").expandtabs(TAB_WIDTH))

    # Indentação

    def _check_block_indentation(self) -> None:
        for statement in self.statements:
            line = statement.line
            if self.script.first_on_line[line] is not statement.tokens[0]:
                continue
            level = self.script.indent_level(line)
            base = self.script.indent_level(statement.base_line) if statement.base_line else -1
            if level is None or base is None or level == base + 1:
                continue
            expected = plural(base + 1, "nível", "níveis")
            message = f"bloco com {expected} de indentação, aqui há {level}"
            self.add(line, REQUIRED, message, "Indentation", "block-indentation")

    def _check_continuation_indentation(self) -> None:
        for statement in self.statements:
            groups = {group.start: group for group in self.groups[id(statement)]}
            stack: list[Group] = []
            for i, token in enumerate(statement.tokens):
                closes = token.kind == "op" and token.text in VALUE_ENDINGS
                if i and self.script.first_on_line.get(token.line) is token:
                    self._check_continuation_line(statement, token, stack, closes)
                if closes:
                    stack.pop()
                if i in groups:
                    stack.append(groups[i])

    def _check_continuation_line(
        self, statement: Statement, token: Token, stack: list[Group], closes: bool
    ) -> None:
        opener_line = stack[-1].opener.line if stack else statement.line
        level = self.script.indent_level(token.line)
        base = self.script.indent_level(opener_line)
        if level is None or base is None:
            return
        extra = 1 if stack and stack[-1].kind in ("array", "dict", "enum") else 2
        # Nos exemplos do guia, o fechamento volta ao recuo da linha que abriu.
        if level == base + extra or (closes and level == base):
            return
        expected = base if closes else base + extra
        message = f"continuação com {plural(expected, 'nível', 'níveis')} de indentação, "
        self.add(
            token.line,
            REQUIRED,
            f"{message}aqui há {level}",
            "Indentation",
            "continuation-indentation",
        )

    # Vírgulas, instruções e quebras

    def _check_trailing_commas(self) -> None:
        for group in self.all_groups:
            if group.kind not in ("array", "dict", "enum") or group.is_empty:
                continue
            last = group.tokens[group.end - 1]
            has_comma = last.text == ","
            if group.is_single_line:
                if has_comma:
                    message = "lista de uma linha sem vírgula final, aqui há uma"
                    self.add(last.line, REQUIRED, message, "Trailing comma", "extra-comma")
            elif not has_comma and self._is_multiline_list(group):
                message = "vírgula final em lista de várias linhas, aqui falta"
                self.add(last.end_line, REQUIRED, message, "Trailing comma", "missing-comma")

    @staticmethod
    def _is_multiline_list(group: Group) -> bool:
        """Falso para uma lista que só ocupa várias linhas por causa do seu único item."""
        tokens = group.tokens
        if tokens[group.end - 1].end_line != group.closer.line:
            return True
        starts = {tokens[start].line for start, end in group.items() if start < end}
        return len(starts) > 1 or group.opener.line not in starts

    def _check_one_statement_per_line(self) -> None:
        section = "One statement per line"
        for semicolon in self.script.semicolons:
            message = "uma instrução por linha, aqui há `;`"
            self.add(semicolon.line, REQUIRED, message, section, "one-statement")
        for statement in self.statements:
            colon = self._header_colon(statement)
            if colon is None or colon == len(statement.tokens) - 1:
                continue
            after = statement.tokens[colon + 1]
            message = f"uma instrução por linha, aqui `{after.text}` vem depois do `:`"
            self.add(after.line, REQUIRED, message, section, "one-statement")

    def _header_colon(self, statement: Statement) -> int | None:
        """Posição do `:` que abre o bloco da instrução, se ela for do tipo que tem bloco."""
        tokens = statement.tokens
        declaration = self.declared[id(statement)]
        if declaration is None:
            return None
        first = declaration.keyword_index
        is_pattern = statement.parent is not None and statement.parent.tokens[0].text == "match"
        is_accessor = tokens[first].text in ("get", "set") and self._is_in_property(statement)
        block_words = ("if", "elif", "else", "for", "while", "match", "func", "class")
        if not (is_pattern or is_accessor or tokens[first].text in block_words):
            return None
        in_lambda = False
        in_loop_type = tokens[first].text == "for"
        for i in depth_zero_indexes(tokens, first, len(tokens)):
            if tokens[i].text == "in":
                in_loop_type = False
            elif tokens[i].text == "func" and i > first:
                in_lambda = True
            elif tokens[i].text == ":" and in_lambda:
                in_lambda = False
            elif tokens[i].text == ":" and not in_loop_type:
                return i
        return None

    def _is_in_property(self, statement: Statement) -> bool:
        parent = statement.parent and self.declared[id(statement.parent)]
        return parent is not None and parent.kind == "var"

    def _check_wrapping(self) -> None:
        section = "Format multiline statements for readability"
        for token in self.script.continuations:
            message = "parênteses para quebrar a linha, aqui há `\\`"
            self.add(token.line, RECOMMENDED, message, section, "backslash")
        for statement in self.statements:
            tokens = statement.tokens
            for token, following in zip(tokens, tokens[1:]):
                if token.text in ("and", "or", "&&", "||") and following.line > token.end_line:
                    message = (
                        f"`{token.text}` no começo da linha de continuação, "
                        "aqui está no fim da linha"
                    )
                    self.add(token.line, REQUIRED, message, section, "operator-at-line-end")
                if token.text == "else" and following.line > token.end_line:
                    message = (
                        "`else` do ternário no começo da linha de continuação, "
                        "como nos exemplos do guia, aqui está no fim da linha"
                    )
                    self.add(token.line, RECOMMENDED, message, section, "else-at-line-end")
            for line in self._nested_ternary_lines(statement):
                message = "ternário dentro de ternário em várias linhas, aqui está em uma só"
                self.add(line, RECOMMENDED, message, section, "nested-ternary")

    def _nested_ternary_lines(self, statement: Statement) -> list[int]:
        tokens = statement.tokens
        segments: list[list[int]] = [[]]  # linhas dos ternários de cada nível aberto
        lines: set[int] = set()
        pending: list[tuple[int, list[list[int]]]] = []
        for i, token in enumerate(tokens):
            if token.kind == "op" and token.text in OPENERS:
                segments.append([])
            elif token.kind == "op" and token.text in VALUE_ENDINGS:
                segments.pop()
            elif token.text in (",", ":") and token.kind == "op":
                segments[-1] = []
            elif token.text == "if" and operator_at(tokens, i):
                segments[-1].append(token.line)
                pending.append((token.line, list(segments)))
        for line, levels in pending:
            if levels[-1].count(line) > 1 or any(line in level for level in levels[:-1]):
                lines.add(line)
        return sorted(lines)

    # Expressões

    def _check_parentheses(self) -> None:
        for group in self.all_groups:
            if group.kind != "group" or not group.is_single_line or group.is_empty:
                continue
            if self._is_parenthesis_needed(group):
                continue
            message = "sem parênteses desnecessários, aqui há em `"
            self.add(
                group.opener.line,
                REQUIRED,
                f"{message}{self._source(group.opener, group.closer)}`",
                "Avoid unnecessary parentheses",
                "parentheses",
            )

    def _is_parenthesis_needed(self, group: Group) -> bool:
        tokens = group.tokens
        inside = group.direct_indexes()
        if any(tokens[i].text == "func" for i in range(group.start, group.end)):
            return True
        operators = [(i, op) for i in inside if (op := operator_at(tokens, i))]
        loosest_index, loosest = min(
            operators,
            key=lambda pair: pair[1].precedence,
            default=(None, Operator(POSTFIX_PRECEDENCE, False)),
        )
        left = operator_at(tokens, group.start - 1)
        right = operator_at(tokens, group.end + 1)
        following = tokens[group.end + 1] if group.end + 1 < len(tokens) else None
        if following is not None and following.text in (".", "(", "["):
            right = Operator(POSTFIX_PRECEDENCE, False)
            if tokens[group.end - 1].kind == "number":
                return True

        if left is None and right is None:
            return False
        if any(is_boolean_operator(tokens, i) for i in inside):
            return True
        if right is not None and loosest.precedence < right.precedence:
            return True
        if left is not None:
            starts_with_unary = loosest.is_unary and loosest_index == group.start + 1
            if left.is_unary or starts_with_unary:
                if loosest.precedence < left.precedence and not starts_with_unary:
                    return True
            elif loosest.precedence <= left.precedence:
                return True
        # Sem os parênteses, o ternário de dentro se juntaria ao de fora.
        is_condition = right is not None and right.precedence == TERNARY_PRECEDENCE
        return is_condition and loosest.precedence == TERNARY_PRECEDENCE

    def _source(self, start: Token, end: Token) -> str:
        return self.script.lines[start.line - 1][start.col : end.end_col]

    def _check_boolean_operators(self) -> None:
        replacements = {"&&": "and", "||": "or", "!": "not"}
        for statement in self.statements:
            for token in statement.tokens:
                if token.kind == "op" and token.text in replacements:
                    message = f"`{replacements[token.text]}`, aqui há `{token.text}`"
                    self.add(
                        token.line, REQUIRED, message, "Boolean operators", "boolean-operator"
                    )

    # Comentários

    def _spaced_region_lines(self) -> set[int]:
        """Linhas em que `# region` com certeza abre uma região.

        Há certeza quando sobra um `#endregion` depois dela, sem um `#region` que ele feche.
        """
        lines: set[int] = set()
        opened, spaced = 0, []
        for token in self.script.comments:
            region = re.match(r"#(\s*)(region|endregion)\b", token.text)
            if region is None or self.script.first_on_line[token.line] is not token:
                continue
            if region.group(2) == "region":
                if region.group(1):
                    spaced.append(token.line)
                else:
                    opened += 1
            elif opened:
                opened -= 1
            elif spaced:
                lines.add(spaced.pop())
        return lines

    def _check_comments(self) -> None:
        section = "Comment spacing"
        unclear: list[Token] = []
        spaced_regions = self._spaced_region_lines()
        for token in self.script.comments:
            first = self.script.first_on_line[token.line]
            is_region = re.match(r"#(region|endregion)\b", token.text)
            width = self._line_width(token.line)
            if first is not token and not is_region and width >= SOFT_LINE_LIMIT:
                message = (
                    "comentário em linha própria, "
                    f"aqui ele está ao lado do código e a linha tem {width} caracteres"
                )
                self.add(token.line, RECOMMENDED, message, section, "inline-comment")
            if is_region:
                continue
            spaced_region = re.match(r"#\s+(region|endregion)\b", token.text)
            if spaced_region and (
                spaced_region.group(1) == "endregion" or token.line in spaced_regions
            ):
                message = (
                    f"`#{spaced_region.group(1)}` sem espaço depois do `#`, "
                    f"aqui há `{token.text[:40]}`"
                )
                self.add(token.line, REQUIRED, message, section, "region-space")
                continue
            if spaced_region:
                message = (
                    f"`{token.text[:40]}` abre uma região de código? "
                    "Se sim, é `#region`, sem espaço depois do `#`"
                )
                self.add(token.line, REVIEW, message, section, "region-space")
                continue
            if token.text.startswith("##") and not token.text.startswith("###"):
                if token.text[2:3] not in ("", " "):
                    message = "espaço depois do `##`, aqui falta"
                    self.add(token.line, REQUIRED, message, section, "comment-space")
                continue
            content = token.text[1:]
            if not content.strip():
                continue
            if not content.startswith(" ") or may_be_code(content.strip()):
                unclear.append(token)

        for block in self._consecutive(unclear):
            first, last = block[0], block[-1]
            where = f", até a linha {last.line}," if last is not first else ""
            message = (
                f"`{first.text[:40]}`{where} é texto ou código desativado? "
                "Texto leva espaço depois do `#`, código não"
            )
            self.add(
                first.line, REVIEW, message, section, "comment-content", (first.line, last.line)
            )

    @staticmethod
    def _consecutive(comments: list[Token]) -> list[list[Token]]:
        """Junta comentários em linhas seguidas e com o mesmo espaçamento."""
        blocks: list[list[Token]] = []
        for token in comments:
            previous = blocks[-1][-1] if blocks else None
            if (
                previous is not None
                and token.line == previous.line + 1
                and token.col == previous.col
                and (token.text[1:2] == " ") == (previous.text[1:2] == " ")
            ):
                blocks[-1].append(token)
            else:
                blocks.append([token])
        return blocks

    # Espaços, aspas e números

    def _check_whitespace(self) -> None:
        for statement in self.statements:
            tokens = statement.tokens
            spaced = self._parameter_default_indexes(statement)
            for i in range(len(tokens)):
                if i not in spaced:
                    self._check_operator_spaces(tokens, i)
                if tokens[i].text == "," and tokens[i].kind == "op":
                    self._check_comma_spaces(tokens, i)
            for group in self.groups[id(statement)]:
                self._check_group_spaces(group)
            for variable in self._variables(statement):
                self._check_type_spaces(variable)
        self._check_vertical_alignment()
        self._check_colon_spaces()

    def _check_colon_spaces(self) -> None:
        """O `:` de blocos e de dicionários. O guia não fala dele, mas os exemplos são iguais."""
        aligned = {f.line for f in self.findings if f.rule == "vertical-alignment"}
        for statement in self.statements:
            tokens = statement.tokens
            colon = self._header_colon(statement)
            if colon and self._gap(tokens[colon - 1], tokens[colon]):
                message = "sem espaço antes do `:`, como nos exemplos do guia, aqui há"
                self.add(
                    tokens[colon].line, RECOMMENDED, message, "Whitespace", "block-colon-spaces"
                )
            for group in self.groups[id(statement)]:
                if group.kind != "dict":
                    continue
                for start, end in group.items():
                    inside = depth_zero_indexes(tokens, start, end)
                    colon = next((i for i in inside if tokens[i].text == ":"), None)
                    if not colon or colon + 1 == end or tokens[colon].line in aligned:
                        continue
                    before = self._gap(tokens[colon - 1], tokens[colon])
                    if before or not self._is_one_space(tokens[colon], tokens[colon + 1]):
                        message = (
                            "dicionário escrito como `chave: valor`, como nos exemplos do guia, "
                            "aqui os espaços são outros"
                        )
                        line = tokens[colon].line
                        self.add(line, RECOMMENDED, message, "Whitespace", "dict-colon-spaces")

    def _check_vertical_alignment(self) -> None:
        """Procura espaços a mais que põem um token na coluna de outro da linha vizinha."""
        reported = {f.line for f in self.findings if f.rule in SPACING_RULES}
        columns: dict[int, set[int]] = {}
        for statement in self.statements:
            for token in statement.tokens:
                columns.setdefault(token.line, set()).add(self._visual_column(token))
        for statement in self.statements:
            for left, right in zip(statement.tokens, statement.tokens[1:]):
                if right.line in reported or self._gap(left, right) in (None, 0):
                    continue
                neighbors = columns.get(right.line - 1, set()) | columns.get(right.line + 1, set())
                if self._gap_text(left, right) != " " and self._visual_column(right) in neighbors:
                    message = f"sem espaços para alinhar na vertical, confira o `{right.text}`"
                    self.add(right.line, REQUIRED, message, "Whitespace", "vertical-alignment")
                    reported.add(right.line)

    def _visual_column(self, token: Token) -> int:
        return len(self.script.lines[token.line - 1][: token.col].expandtabs(TAB_WIDTH))

    def _parameter_default_indexes(self, statement: Statement) -> set[int]:
        """Posições dos `=` de parâmetros sem tipo que usam uma das duas formas do guia."""
        allowed = set()
        tokens = statement.tokens
        for group in self.groups[id(statement)]:
            if group.kind != "params":
                continue
            for parameter in parameters(group):
                sign = parameter.assignment
                if sign is None or sign.text != "=" or parameter.type_tokens:
                    continue
                i = tokens.index(sign)
                if self._gap(tokens[i - 1], sign) == 0 and self._gap(sign, tokens[i + 1]) == 0:
                    allowed.add(i)
        return allowed

    @staticmethod
    def _gap(left: Token, right: Token) -> int | None:
        """Espaços entre dois tokens, ou None se estiverem em linhas diferentes."""
        return right.col - left.end_col if left.end_line == right.line else None

    def _gap_text(self, left: Token, right: Token) -> str:
        return self.script.lines[left.end_line - 1][left.end_col : right.col]

    def _is_one_space(self, left: Token, right: Token) -> bool:
        return self._gap(left, right) is None or self._gap_text(left, right) == " "

    def _check_operator_spaces(self, tokens: list[Token], i: int) -> None:
        token = tokens[i]
        operator = operator_at(tokens, i)
        is_assignment = token.kind == "op" and (token.text in ASSIGNMENTS or token.text == "->")
        if token.text == "in" and token.kind == "name":
            operator = operator or Operator(PRECEDENCE["in"], False)
        if operator is None and not is_assignment:
            return
        if operator is not None and operator.is_unary and token.text != "not":
            return
        wrong = i + 1 < len(tokens) and not self._is_one_space(token, tokens[i + 1])
        has_left_value = i > 0 and not (operator is not None and operator.is_unary)
        wrong = wrong or (has_left_value and not self._is_one_space(tokens[i - 1], token))
        if wrong:
            message = f"um espaço em volta de operadores, confira o `{token.text}`"
            self.add(token.line, REQUIRED, message, "Whitespace", "operator-spaces")

    def _check_comma_spaces(self, tokens: list[Token], i: int) -> None:
        if i + 1 == len(tokens):
            return
        following = tokens[i + 1]
        if following.text in VALUE_ENDINGS and following.kind == "op":
            return
        if not self._is_one_space(tokens[i], following):
            count = len(self._gap_text(tokens[i], following))
            message = f"um espaço depois da vírgula, aqui há {count}"
            self.add(tokens[i].line, REQUIRED, message, "Whitespace", "comma-spaces")

    def _check_group_spaces(self, group: Group) -> None:
        tokens = group.tokens
        first, last = tokens[group.start + 1], tokens[group.end - 1]
        if group.kind == "dict":
            if group.is_single_line and not group.is_empty:
                if not (
                    self._is_one_space(group.opener, first)
                    and self._is_one_space(last, group.closer)
                ):
                    message = "um espaço depois do `{` e um antes do `}`, aqui está diferente"
                    self.add(group.opener.line, REQUIRED, message, "Whitespace", "dict-spaces")
            return
        if group.kind == "array":
            # O guia não ordena isto, mas todos os arrays de uma linha nele são assim.
            has_spaces = self._gap(group.opener, first) or self._gap(last, group.closer)
            if group.is_single_line and not group.is_empty and has_spaces:
                message = (
                    "array sem espaços depois do `[` e antes do `]`, "
                    "como nos exemplos do guia, aqui há"
                )
                self.add(group.opener.line, RECOMMENDED, message, "Whitespace", "array-spaces")
            return
        is_declaration = group.start > 1 and tokens[group.start - 2].text in ("func", "signal")
        if group.kind == "params" and is_declaration:
            # O guia só ordena isto para chamadas, mas as declarações nele também são assim.
            name = tokens[group.start - 1]
            gaps = [(name, group.opener), (group.opener, first), (last, group.closer)]
            if any(self._gap(left, right) for left, right in gaps):
                message = (
                    f"declaração de `{name.text}` sem espaços extras nos parênteses, "
                    "como nos exemplos do guia, aqui há"
                )
                self.add(name.line, RECOMMENDED, message, "Whitespace", "declaration-spaces")
            return
        if group.kind == "group":
            if self._gap(group.opener, first) or self._gap(last, group.closer):
                message = (
                    "expressão sem espaços depois do `(` e antes do `)`, "
                    "como nos exemplos do guia, aqui há"
                )
                self.add(group.opener.line, RECOMMENDED, message, "Whitespace", "group-spaces")
            return
        if group.kind not in ("call", "index"):
            return
        gaps = [(group.opener, first), (last, group.closer)]
        if tokens[group.start - 1].kind != "annotation":
            gaps.append((tokens[group.start - 1], group.opener))
        if group.kind == "call":
            commas = [i for i in group.direct_indexes() if tokens[i].text == ","]
            gaps += [(tokens[i - 1], tokens[i]) for i in commas]
        if any(self._gap(left, right) for left, right in gaps):
            what = "chamada de função" if group.kind == "call" else "acesso com `[]`"
            message = f"{what} sem espaços extras, aqui há"
            self.add(group.opener.line, REQUIRED, message, "Whitespace", "extra-spaces")

    def _check_type_spaces(self, variable: Variable) -> None:
        if variable.colon is None:
            return
        before = self._gap(variable.name, variable.colon)
        after_is_right = self._is_one_space(variable.colon, variable.type_tokens[0])
        if before or not after_is_right:
            message = f"tipo escrito como `{variable.name.text}: Tipo`, aqui os espaços são outros"
            self.add(variable.name.line, REQUIRED, message, "Declared types", "type-spaces")

    def _check_quotes(self) -> None:
        for statement in self.statements:
            for token in statement.tokens:
                if token.kind not in ("string", "path"):
                    continue
                body = token.text.lstrip("r&^$%")
                if body.startswith('"') and token.text[0] != "r":
                    self._check_escaped_quotes(token, body)
                if not body.startswith("'"):
                    continue
                if body.startswith("'''"):
                    needs_single = '"""' in body
                else:
                    needs_single = body.count('"') > body[1:-1].count("'")
                if not needs_single:
                    message = "aspas duplas, aqui há aspas simples sem necessidade"
                    self.add(token.line, REQUIRED, message, "Quotes", "quotes")

    def _check_escaped_quotes(self, token: Token, body: str) -> None:
        escaped = re.findall(r"\\(.)", body, re.S).count('"')
        if not body.startswith('"""') and escaped > body.count("'"):
            message = f"aspas simples quando evitam escapes, aqui há {escaped} `\\\"`"
            self.add(token.line, REQUIRED, message, "Quotes", "escaped-quotes")

    def _check_numbers(self) -> None:
        for statement in self.statements:
            for token in statement.tokens:
                if token.kind == "number":
                    self._check_number(token)

    def _check_number(self, token: Token) -> None:
        text = token.text
        if text[:2] in ("0x", "0X"):
            digits = text[2:]
            if text != text.lower():
                message = f"hexadecimal em minúsculas, aqui há `{text}`"
                self.add(token.line, REQUIRED, message, "Numbers", "hexadecimal-case")
        elif text[:2] in ("0b", "0B"):
            digits = text[2:]
        else:
            digits = re.match(r"[\d_]*", text).group()
            if text.startswith(".") or re.search(r"\.(?!\d)", text):
                message = f"zero antes e depois do ponto, aqui há `{text}`"
                self.add(token.line, REQUIRED, message, "Numbers", "omitted-zero")
        count = len(digits.replace("_", ""))
        if count >= LARGE_NUMBER_DIGITS and "_" not in digits:
            message = f"`_` em número com {LARGE_NUMBER_DIGITS} dígitos ou mais, aqui há `{text}`"
            self.add(token.line, REQUIRED, message, "Numbers", "missing-separator")
        elif count < LARGE_NUMBER_DIGITS and "_" in digits:
            message = f"número pequeno sem `_`, aqui há `{text}`"
            self.add(token.line, RECOMMENDED, message, "Numbers", "extra-separator")

    # Nomes

    def _variables(self, statement: Statement) -> list[Variable]:
        """Variáveis, constantes, parâmetros e variáveis de laço que a instrução declara."""
        tokens = statement.tokens
        found = []
        for i, token in enumerate(tokens[:-1]):
            if token.kind != "name" or tokens[i + 1].kind != "name":
                continue
            if token.text in ("var", "const"):
                in_pattern = i > 0 and tokens[i - 1].kind == "op" and tokens[i - 1].text != ")"
                end = i + 2 if in_pattern else len(tokens)
                found.append(read_variable(tokens, i + 1, end))
            elif token.text == "for" and i == 0:
                end = next((j for j, t in enumerate(tokens) if t.text == "in"), len(tokens))
                found.append(read_variable(tokens, 1, end))
        for group in self.groups[id(statement)]:
            is_setter = (
                group.start == 1 and tokens[0].text == "set" and self._is_in_property(statement)
            )
            if group.kind == "params" or is_setter:
                found += parameters(group)
        return found

    def _check_names(self) -> None:
        for statement in self.statements:
            tokens = statement.tokens
            constants = {
                id(tokens[i + 1]) for i, t in enumerate(tokens[:-1]) if t.text == "const"
            }
            for variable in self._variables(statement):
                self._check_variable_name(variable, id(variable.name) in constants)
            for i, token in enumerate(tokens[:-1]):
                name = tokens[i + 1]
                if token.kind != "name" or name.kind != "name":
                    continue
                if token.text == "func":
                    self._check_name(name, SNAKE_RE, "função em snake_case", "function-name")
                elif token.text == "signal":
                    self._check_name(name, SNAKE_RE, "sinal em snake_case", "signal-name")
                    message = f"o sinal `{name.text}` está no passado?"
                    self.add(name.line, REVIEW, message, "Signals", "signal-tense")
                elif token.text in ("class", "class_name"):
                    self._check_name(name, PASCAL_RE, "classe em PascalCase", "class-name")
                elif token.text == "enum":
                    self._check_name(name, PASCAL_RE, "enum em PascalCase", "enum-name")
                    message = f"o nome do enum `{name.text}` está no singular?"
                    self.add(name.line, REVIEW, message, ENUMS_SECTION, "enum-singular")
                if token.text == "class_name":
                    self._check_file_matches_class(name)
            self._check_node_name(tokens)
        for group in self.all_groups:
            if group.kind == "enum":
                for start, end in group.items():
                    if start < end:
                        self._check_name(
                            group.tokens[start],
                            CONSTANT_RE,
                            "item de enum em CONSTANT_CASE",
                            "enum-item-name",
                        )

    def _check_node_name(self, tokens: list[Token]) -> None:
        """Confere `name = "..."` e `set_name("...")`. O alvo pode não ser um nó."""
        for i, token in enumerate(tokens[:-2]):
            value = tokens[i + 2]
            if token.kind != "name" or value.kind != "string":
                continue
            is_assignment = (
                token.text == "name"
                and tokens[i + 1].text == "="
                and i + 3 == len(tokens)
                and (i == 0 or tokens[i - 1].text == ".")
                and (i > 0 or not self._declares_name)
            )
            is_call = token.text == "set_name" and tokens[i + 1].text == "("
            is_call = is_call and i + 3 < len(tokens) and tokens[i + 3].text == ")"
            text = value.text.lstrip("r&^").strip("\"'")
            if (is_assignment or is_call) and text and not PASCAL_RE.fullmatch(text):
                message = f"`{text}` é o nome de um nó? Se for, deve estar em PascalCase"
                self.add(value.line, REVIEW, message, "Classes and nodes", "node-name")

    def _check_name(self, name: Token, pattern: re.Pattern, what: str, rule: str) -> None:
        section = NAME_SECTIONS[rule]
        if not pattern.fullmatch(name.text):
            message = f"{what}, aqui é `{name.text}`"
            self.add(name.line, REQUIRED, message, section, rule)
        elif pattern is PASCAL_RE and is_all_caps(name.text):
            self.add(name.line, REVIEW, acronym_question(name.text), section, "acronym")

    def _check_variable_name(self, variable: Variable, is_constant: bool) -> None:
        name = variable.name
        loads_class = self._loads_class(variable.value)
        if loads_class:
            what = "classe carregada em PascalCase"
            self._check_name(name, PASCAL_RE, what, "class-name")
        elif is_constant:
            may_be_class = loads_class is None or self._is_type_path(variable.value)
            if not (may_be_class and PASCAL_RE.fullmatch(name.text)):
                self._check_name(name, CONSTANT_RE, "constante em CONSTANT_CASE", "constant-name")
        elif not (loads_class is None and PASCAL_RE.fullmatch(name.text)):
            self._check_name(name, SNAKE_RE, "variável em snake_case", "variable-name")

    def _loads_class(self, value: list[Token]) -> bool | None:
        """Diz se o valor é o carregamento de um script. None quando não dá para saber."""
        is_load = len(value) >= 4 and value[0].text in ("load", "preload") and value[1].text == "("
        if not is_load or value[-1].text != ")" or value[3] is not value[-1]:
            return None if is_load and value[-1].text == ")" else False
        if value[2].kind != "string":
            return None
        path = value[2].text.strip("\"'")
        return path in self.project.script_uids or path.endswith((".gd", ".cs"))

    @staticmethod
    def _is_type_path(value: list[Token]) -> bool:
        names = value[::2]
        return bool(value) and all(t.text == "." for t in value[1::2]) and is_type(names[-1])

    def _check_file_matches_class(self, name: Token) -> None:
        stem = Path(self.path).stem
        expected = to_snake_case(name.text)
        # O guia não diz se o número leva `_`: `Camera3D` pode ser `camera_3d` ou `camera3d`.
        if re.sub(r"_?(\d+)_?", r"\1", stem) != re.sub(r"_?(\d+)_?", r"\1", expected):
            message = f"arquivo com o nome da classe, `{expected}.gd`, aqui é `{stem}.gd`"
            self.add(name.line, REQUIRED, message, "File names", "file-class-name")

    def _check_enum_items(self) -> None:
        for group in self.all_groups:
            if group.kind != "enum" or group.is_empty:
                continue
            previous_line = group.opener.line
            for start, end in group.items():
                if start == end:
                    continue
                if group.tokens[start].line == previous_line:
                    message = "um item de enum por linha, aqui há mais coisas na mesma linha"
                    self.add(previous_line, REQUIRED, message, ENUMS_SECTION, "enum-items")
                    break
                previous_line = group.tokens[end - 1].end_line

    # Tipos

    def _check_types(self) -> None:
        for statement in self.statements:
            declaration = self.declared[id(statement)]
            if declaration is None or declaration.kind != "var" or declaration.name is None:
                continue
            tokens = statement.tokens
            start = declaration.keyword_index + 1
            self._check_type(read_variable(tokens, start, len(tokens)), declaration)

    def _check_type(self, variable: Variable, declaration: Declaration) -> None:
        if variable.assignment is None:
            return
        section = "Inferred types"
        name = variable.name
        written, is_certain, is_constant = written_type(variable.value)
        if variable.assignment.text == ":=":
            if written is None and is_certain:
                message = (
                    "tipo declarado quando ele não aparece no valor, "
                    f"aqui `{name.text}` usa `:=`"
                )
                self.add(name.line, REQUIRED, message, section, "ambiguous-type")
            elif not is_certain:
                message = (
                    f"o valor de `{name.text}` mostra o tipo dela? "
                    "Se não mostra, o tipo deve ser declarado"
                )
                self.add(name.line, REVIEW, message, section, "unclear-type")
            return
        declared = "".join(token.text for token in variable.type_tokens)
        if not declared or declared != written:
            return
        # O guia usa `@export var job: Job = Job.KNIGHT` num exemplo correto.
        is_export = declaration.is_export or self._is_member_export(declaration)
        if is_export and is_constant:
            return
        message = f"`:=` quando o tipo já aparece no valor, aqui `{declared}` está repetido"
        self.add(name.line, REQUIRED, message, section, "redundant-type")

    def _is_member_export(self, declaration: Declaration) -> bool:
        return any(m.statement is declaration.statement and m.is_export for m in self.members)

    # Cabeçalho

    def _check_header(self) -> None:
        section = "Class declaration"
        previous = None
        for member in self.members:
            kinds = [a.text.lstrip("@") for a in member.annotations if a.text in ("@tool", "@icon")]
            if member.kind in ("class_name", "extends"):
                kinds.append(member.kind)
            for kind in dict.fromkeys(kinds):
                if kind == "tool" and member.statement.line != 1:
                    message = "`@tool` na primeira linha, aqui está em outra"
                    self.add(member.statement.line, REQUIRED, message, section, "tool-line")
                elif previous and HEADER_ORDER.index(kind) < HEADER_ORDER.index(previous):
                    message = f"`{kind}` antes de `{previous}`, aqui está depois"
                    self.add(member.statement.line, REQUIRED, message, section, "header-order")
                else:
                    previous = kind
        for member in self.members:
            tokens = member.statement.tokens
            if member.kind == "class_name" and any(t.text == "extends" for t in tokens):
                # O guia não ordena isto, mas todos os exemplos dele são assim.
                message = (
                    "`class_name` e `extends` em linhas separadas, como nos exemplos do guia, "
                    "aqui estão na mesma"
                )
                self.add(member.line, RECOMMENDED, message, section, "header-same-line")
        header: Declaration | None = None
        for member in self.members:
            if member.kind in ("class_name", "extends"):
                header = header or member
            elif header and any(a.text == "@static_unload" for a in member.annotations):
                message = f"`@static_unload` antes de `{header.kind}`, aqui está depois"
                self._recommend_order(member, message, "static-unload-order")
        headers = [m.statement.line for m in self.members if m.kind in ("class_name", "extends")]
        docs = [c.line for c in self.script.comments if re.match(r"##(?!#)", c.text)]
        if headers and docs and docs[0] < headers[-1]:
            message = "documentação da classe depois do `extends`, aqui está antes"
            self.add(docs[0], REQUIRED, message, section, "header-doc")

    # Membros: ordem, linhas em branco, variáveis e nomes privados

    def _check_scope(self, members: list[Declaration], owner: Declaration | None) -> None:
        inherited = self.project.inherited_methods(self.path, owner)
        self._check_order(members, inherited)
        self._check_public_first(members, inherited)
        self._check_blank_lines_around(members, is_inner=owner is not None)
        self._check_member_variables(members)
        self._check_virtual_names(members, inherited, owner)
        self._check_private_names(members, owner)
        for member in members:
            if member.kind == "func":
                self._check_function_body(member)
            elif member.kind == "class":
                self._check_inner_class(member)
                self._check_scope(read_declarations(member.statement.children), member)

    def _check_inner_class(self, member: Declaration) -> None:
        separate = [a for a in member.annotations if a.line != member.statement.line]
        parts = [f"`{a.text}`" for a in separate if a.text == "@abstract"]
        body = member.statement.children
        if body and body[0].tokens[0].text == "extends":
            parts.append("`extends`")
        if parts:
            message = f"classe interna declarada numa linha só, aqui {' e '.join(parts)} está fora"
            self.add(member.line, REQUIRED, message, "Class declaration", "inner-class-line")

    def _check_order(self, members: list[Declaration], inherited: set[str]) -> None:
        latest: tuple[float, str, str] | None = None
        first_plain: Declaration | None = None  # primeira variável que não é estática
        first_class: Declaration | None = None
        first_method: Declaration | None = None
        static_var: Declaration | None = None
        physics: Declaration | None = None
        init: Declaration | None = None
        enter_tree: Declaration | None = None
        first_regular: Declaration | None = None  # primeiro método que não é estático
        other_virtuals: list[str] = []
        ready_line = next((m.line for m in members if m.name and m.name.text == "_ready"), None)

        for member in members:
            if member.name is None and member.kind != "enum":
                continue
            name = member.name.text if member.name else "enum"
            if member.kind == "class":
                first_class = first_class or member
                continue
            if member.kind not in ("signal", "enum", "const", "var", "func"):
                continue
            if first_class is not None:
                self._recommend_order(
                    member, f"classes internas no fim, aqui `{name}` vem depois de uma"
                )

            if member.kind == "func" and member.is_static:
                if name == "_static_init" and first_method is not None:
                    self._recommend_order(member, "`_static_init` antes dos outros métodos")
                elif init is not None and ready_line is not None and member.line < ready_line:
                    message = f"`_ready` logo depois de `_init`, aqui `{name}` está entre os dois"
                    self.add(member.line, REQUIRED, message, METHODS_SECTION, "order")
                elif first_regular is not None:
                    message = (
                        "métodos estáticos antes dos outros métodos, "
                        f"aqui `{name}` vem depois de `{first_regular.name.text}`"
                    )
                    self._recommend_order(member, message)
                first_method = first_method or member
                continue
            if member.kind == "var" and member.is_static:
                static_var = static_var or member
                if first_method is not None:
                    message = f"propriedades antes dos métodos, aqui `{name}` vem depois"
                    self.add(member.line, REQUIRED, message, PROPERTIES_SECTION, "order")
                elif first_plain is not None:
                    self._recommend_order(
                        member, f"variáveis estáticas antes das outras, aqui `{name}` vem depois"
                    )
                continue

            if member.kind == "func":
                first_regular = first_regular or member
                if name in CLASS_SPECIFIC_VIRTUALS and name not in inherited:
                    self._review_class_specific(member, latest)
                    first_method = first_method or member
                    continue
                if name == "_enter_tree":
                    self._check_enter_tree_order(member, latest)
                    enter_tree = member
                    first_method = first_method or member
                    continue
                if name == "_process" and physics is not None:
                    self._recommend_order(
                        member, "`_process` antes de `_physics_process`, aqui vem depois"
                    )
                elif name in ("_process", "_physics_process"):
                    # O exemplo completo do guia põe `_unhandled_input` antes de `_physics_process`.
                    allowed = "_unhandled_input" if name == "_physics_process" else ""
                    before = next((other for other in other_virtuals if other != allowed), None)
                    if before is not None:
                        self._recommend_order(
                            member,
                            f"`{name}` antes dos demais métodos do Godot, "
                            f"aqui vem depois de `{before}`",
                        )
                elif name == "_init":
                    init = member
                    if enter_tree is not None:
                        message = "`_init` antes de `_enter_tree`, aqui vem depois"
                        self.add(member.line, REQUIRED, message, METHODS_SECTION, "order")
                elif self._order_key(member, inherited) == "virtual":
                    other_virtuals.append(name)
                if name == "_physics_process":
                    physics = physics or member
            elif member.kind == "var":
                first_plain = first_plain or member

            key = self._order_key(member, inherited)
            rank, label = ORDER[key]
            if key == "overridden_func" and latest is not None and latest[0] > rank:
                self._recommend_order(
                    member,
                    f"{label} antes dos outros métodos, "
                    f"aqui `{name}` vem depois de `{latest[2]}`",
                )
                continue
            section = PROPERTIES_SECTION if rank < ORDER["init"][0] else METHODS_SECTION
            if latest is not None and rank < latest[0]:
                message = f"{label} antes de {latest[1]}, aqui `{name}` vem depois de `{latest[2]}`"
                self.add(member.line, REQUIRED, message, section, "order")
            elif member.kind != "func" and first_method is not None:
                message = f"propriedades antes dos métodos, aqui `{name}` vem depois"
                self.add(member.line, REQUIRED, message, section, "order")
            else:
                if member.kind in ("signal", "enum") and static_var is not None:
                    message = (
                        f"{label} antes das variáveis, "
                        f"aqui `{name}` vem depois de `{static_var.name.text}`"
                    )
                    self.add(member.line, REQUIRED, message, section, "order")
                if member.kind == "const" and static_var is not None:
                    self._recommend_order(
                        member,
                        f"constantes antes das variáveis estáticas, aqui `{name}` vem depois",
                    )
                latest = (rank, label, name)
            if member.kind == "func":
                first_method = first_method or member

    def _check_enter_tree_order(
        self, member: Declaration, latest: tuple[float, str, str] | None
    ) -> None:
        if latest is None:
            return
        rank, label, name = latest
        if rank > ORDER["virtual"][0]:
            message = f"métodos do Godot antes de {label}, aqui `_enter_tree` vem depois de `{name}`"
            self.add(member.line, REQUIRED, message, METHODS_SECTION, "order")
        elif rank >= ORDER["ready"][0]:
            message = f"`_enter_tree` entre `_init` e `_ready`, aqui vem depois de `{name}`"
            self._recommend_order(member, message)

    def _recommend_order(
        self, member: Declaration, message: str, rule: str = "order-list"
    ) -> None:
        self.add(member.line, RECOMMENDED, message, "Code order", rule)

    def _review_class_specific(
        self, member: Declaration, latest: tuple[float, str, str] | None
    ) -> None:
        if latest is not None and latest[0] > ORDER["virtual"][0]:
            message = (
                f"`{member.name.text}` sobrescreve um método do Godot? "
                "Se sim, deve vir antes dos seus métodos"
            )
            self.add(member.line, REVIEW, message, METHODS_SECTION, "order-unclear")

    def _check_public_first(self, members: list[Declaration], inherited: set[str]) -> None:
        """Públicos antes de privados nos grupos que a ordem principal trata como um só."""
        first_private: dict[str, str] = {}
        for member in members:
            if member.kind not in ("var", "func") or member.name is None:
                continue
            name = member.name.text
            if name == "_static_init":
                continue
            if member.is_static:
                group = f"static {member.kind}"
            else:
                group = self._order_key(member, inherited)
                if group not in ("export", "onready", "overridden_func"):
                    continue
            if name.startswith("_"):
                first_private.setdefault(group, name)
            elif group in first_private:
                self._recommend_order(
                    member,
                    f"públicos antes de privados, aqui `{name}` vem depois de "
                    f"`{first_private[group]}`",
                    "public-first",
                )

    @staticmethod
    def _order_key(member: Declaration, inherited: set[str]) -> str:
        if member.kind == "var":
            if member.is_export:
                return "export"
            if member.is_onready:
                return "onready"
            return "private_var" if member.name.text.startswith("_") else "public_var"
        if member.kind == "func":
            name = member.name.text
            if name in ("_init", "_ready"):
                return name.lstrip("_")
            if name in ENGINE_VIRTUALS:
                return "virtual"
            if name in inherited:
                return "overridden_func"
            return "private_func" if name.startswith("_") else "public_func"
        return member.kind

    def _check_blank_lines_around(self, members: list[Declaration], is_inner: bool) -> None:
        # O exemplo do guia deixa só uma linha antes da função de uma classe interna.
        allowed = (1, 2) if is_inner else (2,)
        for above, below in zip(members, members[1:]):
            if not {above.kind, below.kind} & {"func", "class"}:
                continue
            if above.statement.end_line == below.first_line:
                continue
            start = self._last_line_with_comments(above, below)
            runs = self._blank_runs(start + 1, below.first_line - 1)
            line = below.first_line
            counts = []
            if above.kind in ("func", "class"):
                counts.append(runs[0] if runs else 0)
            if below.kind in ("func", "class"):
                counts.append(runs[-1] if runs else 0)
            wrong = next((count for count in counts if count not in allowed), None)
            if wrong is not None:
                message = f"duas linhas em branco em volta de funções e classes, aqui há {wrong}"
                self.add(line, REQUIRED, message, "Blank lines", "blank-lines", (start, line))

    def _last_line_with_comments(self, above: Declaration, below: Declaration) -> int:
        """Última linha do bloco de cima, com os comentários que ainda têm o recuo dele."""
        last = above.statement.end_line
        base = self.script.indent_width(above.statement.line)
        for line in range(last + 1, below.first_line):
            if self.script.is_comment_line(line) and self.script.indent_width(line) > base:
                last = line
        return last

    def _blank_runs(self, start: int, end: int) -> list[int]:
        runs, count = [], 0
        for line in range(start, end + 1):
            if self.script.is_blank(line):
                count += 1
            elif count:
                runs.append(count)
                count = 0
        return runs + ([count] if count else [])

    def _check_member_variables(self, members: list[Declaration]) -> None:
        for member in members:
            if member.kind != "var" or member.name is None:
                continue
            if member.is_export or member.is_onready or member.statement.children:
                continue
            name = member.name.text
            users = [m for m in members if m is not member and self._uses_member(m, name)]
            if len(users) == 1 and users[0].kind == "func" and users[0].name:
                message = (
                    f"o valor de `{name}` precisa sobreviver fora de `{users[0].name.text}`, "
                    "o único método que a usa?"
                )
                self.add(member.line, REVIEW, message, "Member variables", "member-variable")

    def _uses_member(self, user: Declaration, name: str) -> bool:
        statements = [user.statement, *user.statement.walk()]
        shadowed = user.kind == "func" and any(
            variable.name.text == name for s in statements for variable in self._variables(s)
        )
        for statement in statements:
            tokens = statement.tokens
            for i, token in enumerate(tokens):
                if token.kind != "name" or token.text != name:
                    continue
                after_dot = i > 0 and tokens[i - 1].text == "."
                on_self = after_dot and i > 1 and tokens[i - 2].text == "self"
                if on_self or (not after_dot and not shadowed):
                    return True
        return False

    def _check_virtual_names(
        self, members: list[Declaration], inherited: set[str], owner: Declaration | None
    ) -> None:
        for member in members:
            if member.kind != "func" or member.name is None or member.is_static:
                continue
            name = member.name.text
            if name.startswith("_") or name in inherited:
                continue
            if any(a.text == "@abstract" for a in member.annotations):
                message = f"`_` antes do nome de método que deve ser sobrescrito, aqui é `{name}`"
                self.add(member.line, REQUIRED, message, FUNCTIONS_SECTION, "virtual-name")
            elif self._is_stub(member) and self._is_public(name, owner):
                message = f"`{name}` só tem `pass`: deve ser sobrescrito? Se sim, leva `_` no nome"
                self.add(member.line, REVIEW, message, FUNCTIONS_SECTION, "virtual-name")

    @staticmethod
    def _is_stub(function: Declaration) -> bool:
        tokens = function.statement.tokens
        body = function.statement.children
        if body:
            return len(body) == 1 and [t.text for t in body[0].tokens] == ["pass"]
        return [t.text for t in tokens[-2:]] == [":", "pass"]

    def _check_private_names(self, members: list[Declaration], owner: Declaration | None) -> None:
        for member in members:
            if member.kind not in ("var", "func") or member.name is None or member.is_export:
                continue
            is_abstract = any(a.text == "@abstract" for a in member.annotations)
            if member.kind == "func" and is_abstract:
                continue  # já conferido como método a sobrescrever
            name = member.name.text
            if name.startswith("_") or self._is_public(name, owner):
                continue
            message = f"`_` antes de nome privado, aqui é `{name}`, que nenhum outro arquivo usa"
            self.add(member.line, REQUIRED, message, FUNCTIONS_SECTION, "private-name")

    def _is_public(self, name: str, owner: Declaration | None) -> bool:
        """Diz se o nome aparece em outro arquivo ou, numa classe interna, fora dela."""
        return self.project.is_used_outside(name, self.path) or (
            owner is not None and self._is_used_outside_class(name, owner)
        )

    def _is_used_outside_class(self, name: str, owner: Declaration) -> bool:
        first, last = owner.statement.line, owner.statement.end_line
        return any(
            token.text == name and not first <= token.line <= last
            for statement in self.statements
            for token in statement.tokens
        )

    # Corpo das funções

    def _check_function_body(self, function: Declaration) -> None:
        statement = function.statement
        body = list(statement.walk())
        for line, count in self._long_blank_runs(statement):
            message = f"uma linha em branco entre as seções da função, aqui há {count}"
            span = (line - count, line)
            self.add(line, REQUIRED, message, "Blank lines", "blank-lines-inside", span)
        has_blank_line = any(
            self.script.is_blank(line) for line in range(statement.line + 1, statement.end_line)
        )
        is_long = len(body) >= LOGICAL_SECTIONS_MIN_STATEMENTS
        if is_long and not has_blank_line and function.name is not None:
            message = (
                "linha em branco entre as partes da função, "
                f"aqui `{function.name.text}` tem {len(body)} instruções e nenhuma"
            )
            span = (statement.line, statement.end_line)
            self.add(function.line, RECOMMENDED, message, "Blank lines", "logical-sections", span)
        for child in body:
            declaration = self.declared[id(child)]
            if declaration and declaration.kind == "var" and declaration.name:
                self._check_local_variable(declaration)

    def _long_blank_runs(self, statement: Statement) -> list[tuple[int, int]]:
        result, count = [], 0
        for line in range(statement.line + 1, statement.end_line + 1):
            if self.script.is_blank(line):
                count += 1
                continue
            if count > 1:
                result.append((line, count))
            count = 0
        return result

    def _check_local_variable(self, declaration: Declaration) -> None:
        statement = declaration.statement
        siblings = statement.parent.children
        position = siblings.index(statement)
        target = self._closest_use(siblings[position + 1 :], declaration.name.text)
        if target is None:
            return
        following = [x for s in siblings[position + 1 :] for x in (s, *s.walk())]
        between = following[: following.index(target)]
        if any(not self._declares_local(s) for s in between):
            name = declaration.name
            tokens = statement.tokens
            variable = read_variable(tokens, declaration.keyword_index + 1, len(tokens))
            if is_fixed_value(variable.value):
                message = (
                    "variável local perto do primeiro uso, "
                    f"aqui `{name.text}` só é usada a partir da linha {target.line}"
                )
                self.add(name.line, REQUIRED, message, "Local variables", "local-variable")
                return
            message = (
                f"`{name.text}` pode descer para perto do primeiro uso, "
                f"na linha {target.line}, sem mudar o resultado?"
            )
            self.add(name.line, REVIEW, message, "Local variables", "local-variable")

    def _declares_local(self, statement: Statement) -> bool:
        declaration = self.declared[id(statement)]
        return declaration is not None and declaration.kind in ("var", "const")

    def _closest_use(self, block: list[Statement], name: str) -> Statement | None:
        """A instrução antes da qual a variável poderia ser declarada, o mais perto do uso."""
        users = [s for s in block if any(uses_name(x, name) for x in (s, *s.walk()))]
        if not users:
            return None
        first = users[0]
        is_branch = first.tokens[0].text in ("if", "elif", "else")
        if is_branch and len(users) == 1 and not uses_name(first, name):
            return self._closest_use(first.children, name)
        position = block.index(first)
        while position > 0 and block[position].tokens[0].text in ("elif", "else"):
            position -= 1
        return block[position]


def uses_name(statement: Statement, name: str) -> bool:
    tokens = statement.tokens
    return any(
        token.kind == "name" and token.text == name and (i == 0 or tokens[i - 1].text != ".")
        for i, token in enumerate(tokens)
    )


def is_fixed_value(value: list[Token]) -> bool:
    """Diz se o valor é sempre o mesmo, em qualquer ponto da função. Vale também sem valor."""
    return all(
        token.kind in ("number", "string", "op") or token.text in ("true", "false", "null")
        for token in value
    )


def is_all_caps(name: str) -> bool:
    return len(re.findall(r"[A-Z]", name)) > 1 and name == name.upper()


def acronym_question(name: str) -> str:
    return f"`{name}` é uma sigla? Se não for, o nome deve estar em PascalCase"


def to_snake_case(name: str) -> str:
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    name = re.sub(r"(\d)([A-Z][a-z])", r"\1_\2", name)
    return re.sub(r"([a-z])([A-Z\d])", r"\1_\2", name).lower()


def is_type(token: Token) -> bool:
    if token.kind != "name":
        return False
    text = token.text
    if text in ("int", "float", "bool", "AABB", "RID"):
        return True
    return text[0].isupper() and any(char.islower() for char in text)


def written_type(value: list[Token]) -> tuple[str | None, bool, bool]:
    """O tipo escrito no valor, se há certeza sobre isso e se o valor é `Tipo.CONSTANTE`."""
    indexes = depth_zero_indexes(value, 0, len(value))
    casts = [i for i in indexes if value[i].text == "as" and value[i].kind == "name"]
    if casts:
        return "".join(token.text for token in value[casts[-1] + 1 :]), True, False

    size = 0
    while size < len(value) and value[size].kind == "name" and value[size].text not in KEYWORDS:
        size += 1
        if size + 1 < len(value) and value[size].text == "." and value[size + 1].kind == "name":
            size += 1
        else:
            break
    path = value[:size]
    owner = path[:-2]
    if path and size == len(value) and owner and is_type(owner[-1]):
        if CONSTANT_RE.fullmatch(path[-1].text):
            is_certain = owner[-1].text in BUILTIN_VALUE_TYPES
            return "".join(token.text for token in owner), is_certain, True
    is_whole_call = (
        path
        and size < len(value)
        and value[size].text == "("
        and value[-1].text == ")"
        and [i for i in indexes if i >= size] == [size, len(value) - 1]
    )
    if is_whole_call and path[-1].text == "new" and owner and is_type(owner[-1]):
        return "".join(token.text for token in owner), True, False
    if is_whole_call and is_type(path[-1]):
        return "".join(token.text for token in path), True, False

    mentions = [i for i in indexes if is_type(value[i]) and (i == 0 or value[i - 1].text != "is")]
    return None, not mentions, False


def may_be_code(comment: str) -> bool:
    """Falso só quando o texto não pode ser GDScript, como em duas palavras soltas seguidas."""
    try:
        tokens = [t for t in tokenize(comment) if t.kind not in ("comment", "newline")]
    except CheckError:
        return False
    if not tokens:
        return False
    for left, right in zip(tokens, tokens[1:]):
        starts_value = right.kind in ("number", "string", "path") or (
            right.kind == "name" and right.text not in KEYWORDS
        )
        if left.is_value_end and starts_value:
            return False
    return True


# --------------------------------------------------------------------------------------------------
# Regras para os outros arquivos
# --------------------------------------------------------------------------------------------------

NODE_RE = re.compile(r'\[node name="((?:[^"\\]|\\.)*)"(.*)\]\s*$')


def check_scene(text: str) -> list[Finding]:
    findings = []
    for number, line in enumerate(text.split("\n"), 1):
        match = NODE_RE.match(line)
        # Sem `type` nem `instance`, o nó foi criado e nomeado em outra cena.
        if not match or not re.search(r"\b(type|instance)=", match.group(2)):
            continue
        name, section = match.group(1), "Classes and nodes"
        if not PASCAL_RE.fullmatch(name):
            message = f"nome de nó em PascalCase, aqui é `{name}`"
            findings.append(Finding(number, REQUIRED, message, section, "node-name"))
        elif is_all_caps(name):
            findings.append(Finding(number, REVIEW, acronym_question(name), section, "acronym"))
    return findings


def check_file_name(path: str) -> list[Finding]:
    stem = Path(path).stem
    if FILE_NAME_RE.fullmatch(stem):
        return []
    message = f"nome de arquivo em snake_case, aqui é `{Path(path).name}`"
    return [Finding(0, REQUIRED, message, "File names", "file-name")]


# --------------------------------------------------------------------------------------------------
# Mudanças da branch
# --------------------------------------------------------------------------------------------------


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
# Conferência do projeto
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


class ProjectChecker:
    def __init__(self, root: Path, base: str | None):
        self.root = root
        self.repository = Repository(root)
        self.commit = self.repository.starting_point(base or self.repository.default_base())
        self.changes = [
            change
            for change in self.repository.changes(self.commit)
            if not change.path.startswith("addons/")
        ]

    def check(self) -> list[tuple[str, Finding]]:
        self._read_project()
        results = []
        for change in self.changes:
            findings = self._check_name(change)
            if change.path.endswith(".gd"):
                findings += self._check_script(change)
            elif change.path.endswith(".tscn"):
                findings += self._check_scene(change)
            findings = [finding for finding in findings if RULES[finding.rule]]
            findings.sort(key=lambda finding: finding.line)
            results += [(change.path, finding) for finding in findings]
        return results

    def _read_project(self) -> None:
        paths = [p for p in self.repository.files() if not p.startswith("addons/")]
        code = {p: read_text(self.root, p) for p in paths if is_code(p)}
        words = {p: names_in(p, text) for p, text in code.items()}
        texts = {p: text for p, text in code.items() if p.endswith(".gd")}
        uids = {
            read_text(self.root, path).strip(): path.removesuffix(".uid")
            for path in paths
            if path.endswith((".gd.uid", ".cs.uid"))
        }
        self.project = Project(words, uids, texts)

        old_words, old_texts = dict(words), dict(texts)
        for change in self.changes:
            old_words.pop(change.path, None)
            old_texts.pop(change.path, None)
        for change in self.changes:
            if change.old_path and is_code(change.old_path):
                try:
                    old_text = self.repository.old_text(self.commit, change.old_path)
                    if change.old_path.endswith(".gd"):
                        old_texts[change.old_path] = old_text
                    old_words[change.old_path] = names_in(change.old_path, old_text)
                except CheckError:
                    old_words[change.old_path] = set()
        self.old_project = Project(old_words, uids, old_texts)

    def _check_name(self, change: Change) -> list[Finding]:
        if change.old_path and Path(change.old_path).name == Path(change.path).name:
            return []
        is_imported = (self.root / f"{change.path}.import").is_file()
        if Path(change.path).suffix in GODOT_FILE_SUFFIXES or is_imported:
            return check_file_name(change.path)
        return []

    def _check_script(self, change: Change) -> list[Finding]:
        text = read_text(self.root, change.path)
        script = read_script(change.path, text)
        findings = ScriptChecker(change.path, script, self.project).check()
        if change.old_path is None:
            return findings
        old_text = self.repository.old_text(self.commit, change.old_path)
        try:
            old_script = Script(old_text)
            old_findings = ScriptChecker(change.old_path, old_script, self.old_project).check()
        except CheckError:
            old_findings = []
        return keep_from_branch(findings, old_findings, compare(old_text, text))

    def _check_scene(self, change: Change) -> list[Finding]:
        text = read_text(self.root, change.path)
        findings = check_scene(text)
        if not findings or change.old_path is None:
            return findings
        old_text = self.repository.old_text(self.commit, change.old_path)
        return keep_from_branch(findings, check_scene(old_text), compare(old_text, text))


def is_code(path: str) -> bool:
    return path.endswith((".gd", ".tscn"))


def compare(old_text: str, new_text: str) -> LineChanges:
    return LineChanges(old_text.split("\n"), new_text.split("\n"))


def guide_links() -> dict[str, str]:
    """`arquivo:linha` do guia para cada trecho citado pelas regras."""
    try:
        lines = GUIDE_PATH.read_text(encoding="utf-8").split("\n")
    except OSError as error:
        raise CheckError(f"não consegui ler o guia em {GUIDE_PATH}: {error.strerror}") from None
    links = {}
    for quote in (*GUIDE_QUOTES.values(), PROPERTIES_ORDER_QUOTE):
        number = next((i for i, line in enumerate(lines, 1) if quote in line), None)
        if number is None:
            raise CheckError(f"não encontrei no guia o trecho `{quote}`")
        links[quote] = f"{GUIDE_PATH.name}:{number}"
    return links


def quote_for(finding: Finding) -> str:
    if finding.rule == "order" and finding.section == PROPERTIES_SECTION:
        return PROPERTIES_ORDER_QUOTE
    return GUIDE_QUOTES[finding.rule]


def report(root: Path, results: list[tuple[str, Finding]]) -> None:
    links = guide_links()
    printed = set()
    counts = {REQUIRED: 0, RECOMMENDED: 0, REVIEW: 0}
    if results:
        print(f"guia: {GUIDE_PATH}\n")
    for path, finding in results:
        # O caminho parte da pasta atual para o terminal conseguir abrir o link.
        file = Path(os.path.relpath(root / path)).as_posix()
        place = f"{file}:{finding.line}" if finding.line else file
        text = (
            f"{place}\n"
            f"  {finding.level}: {finding.message} [{finding.section}: {finding.rule}]\n"
            f"  guia: {links[quote_for(finding)]}\n"
        )
        if text not in printed:
            printed.add(text)
            counts[finding.level] += 1
            print(f"{len(printed)}. {text}")
    print(", ".join(f"{count} {level}" for level, count in counts.items()))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(
        description="Confere se as mudanças da branch seguem o GDScript style guide do Godot.",
        epilog=f"Guia {'.'.join(map(str, GUIDE_VERSION))}: {GUIDE_URL}",
    )
    parser.add_argument("--base", help="branch de comparação; sem ela, a padrão do remoto")
    arguments = parser.parse_args()
    try:
        root = find_project_root(Path.cwd())
        version = godot_version(root)
        if version is not None and version > GUIDE_VERSION:
            print(
                f"aviso: o projeto usa o Godot {version[0]}.{version[1]}, "
                f"mas o script segue o guia do {GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}: "
                f"{GUIDE_URL}\n",
                flush=True,
            )
        results = ProjectChecker(root, arguments.base).check()
        report(root, results)
    except CheckError as error:
        print(f"erro: {error}", file=sys.stderr)
        return 2
    except Exception as error:
        traceback.print_exc()
        print(f"erro: falha inesperada no script: {error!r}", file=sys.stderr)
        return 2
    return 1 if any(finding.level == REQUIRED for _, finding in results) else 0


if __name__ == "__main__":
    sys.exit(main())
