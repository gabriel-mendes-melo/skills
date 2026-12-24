"""O índice das regras: uma linha para cada uma, com o método que a confere.

Para desligar uma regra só numa execução, use o `--disable-rules`. Para desligá-la sempre, troque o
`True` dela por `False`. Uma regra fora daqui não é conferida.
"""

from __future__ import annotations

from findings import CheckError, Entry, RuleList
from rules.custom_rules import dead_code
from rules.official_style_guide import (
    blank_lines,
    boolean_operators,
    code_order,
    comments,
    encoding,
    enum_items,
    file_header,
    file_names,
    indentation,
    inferred_types,
    inner_classes,
    line_length,
    local_variables,
    member_variables,
    multiline_statements,
    names,
    numbers,
    one_statement,
    parentheses,
    quotes,
    trailing_comma,
    underscore_prefix,
    whitespace,
)

# Os métodos rodam nesta ordem, que também é a dos resultados de uma mesma linha do código.
OFFICIAL_STYLE_GUIDE = RuleList(
    Entry(True, encoding.BYTE_ORDER_MARK, script=encoding.check),
    Entry(True, encoding.ENCODING, script=encoding.check),
    Entry(True, encoding.LINE_ENDING, script=encoding.check),
    Entry(True, encoding.END_OF_FILE, script=encoding.check),
    Entry(True, encoding.TABS, script=encoding.check),
    Entry(True, line_length.LINE_LENGTH, script=line_length.check),
    Entry(True, line_length.LINE_LENGTH_SOFT, script=line_length.check),
    Entry(True, indentation.BLOCK_INDENTATION, script=indentation.check),
    Entry(True, indentation.CONTINUATION_INDENTATION, script=indentation.check),
    Entry(True, trailing_comma.MISSING_COMMA, script=trailing_comma.check),
    Entry(True, trailing_comma.EXTRA_COMMA, script=trailing_comma.check),
    Entry(True, one_statement.ONE_STATEMENT, script=one_statement.check),
    Entry(True, multiline_statements.BACKSLASH, script=multiline_statements.check),
    Entry(True, multiline_statements.OPERATOR_AT_LINE_END, script=multiline_statements.check),
    Entry(True, multiline_statements.ELSE_AT_LINE_END, script=multiline_statements.check),
    Entry(True, multiline_statements.NESTED_TERNARY, script=multiline_statements.check),
    Entry(True, parentheses.PARENTHESES, script=parentheses.check),
    Entry(True, boolean_operators.BOOLEAN_OPERATOR, script=boolean_operators.check),
    Entry(True, comments.INLINE_COMMENT, script=comments.check),
    Entry(True, comments.REGION_SPACE, script=comments.check),
    Entry(True, comments.COMMENT_SPACE, script=comments.check),
    Entry(True, comments.COMMENT_CONTENT, script=comments.check),
    Entry(True, whitespace.OPERATOR_SPACES, script=whitespace.check),
    Entry(True, whitespace.COMMA_SPACES, script=whitespace.check),
    Entry(True, whitespace.DICT_SPACES, script=whitespace.check),
    Entry(True, whitespace.ARRAY_SPACES, script=whitespace.check),
    Entry(True, whitespace.DECLARATION_SPACES, script=whitespace.check),
    Entry(True, whitespace.GROUP_SPACES, script=whitespace.check),
    Entry(True, whitespace.EXTRA_SPACES, script=whitespace.check),
    Entry(True, whitespace.TYPE_SPACES, script=whitespace.check),
    Entry(True, whitespace.VERTICAL_ALIGNMENT, script=whitespace.check),
    Entry(True, whitespace.BLOCK_COLON_SPACES, script=whitespace.check),
    Entry(True, whitespace.DICT_COLON_SPACES, script=whitespace.check),
    Entry(True, quotes.ESCAPED_QUOTES, script=quotes.check),
    Entry(True, quotes.QUOTES, script=quotes.check),
    Entry(True, numbers.HEXADECIMAL_CASE, script=numbers.check),
    Entry(True, numbers.OMITTED_ZERO, script=numbers.check),
    Entry(True, numbers.MISSING_SEPARATOR, script=numbers.check),
    Entry(True, numbers.EXTRA_SEPARATOR, script=numbers.check),
    Entry(True, names.CLASS_NAME, script=names.check),
    Entry(True, names.NODE_NAME, script=names.check, scene=names.check_scene),
    Entry(True, names.CLASS_ACRONYM, script=names.check, scene=names.check_scene),
    Entry(True, names.ENUM_ACRONYM, script=names.check),
    Entry(True, names.FUNCTION_NAME, script=names.check),
    Entry(True, names.VARIABLE_NAME, script=names.check),
    Entry(True, names.SIGNAL_NAME, script=names.check),
    Entry(True, names.SIGNAL_TENSE, script=names.check),
    Entry(True, names.CONSTANT_NAME, script=names.check),
    Entry(True, names.ENUM_NAME, script=names.check),
    Entry(True, names.ENUM_SINGULAR, script=names.check),
    Entry(True, names.ENUM_ITEM_NAME, script=names.check),
    Entry(True, file_names.FILE_NAME, file_name=file_names.check_path),
    Entry(True, file_names.FILE_CLASS_NAME, script=file_names.check),
    Entry(True, enum_items.ENUM_ITEMS, script=enum_items.check),
    Entry(True, inferred_types.AMBIGUOUS_TYPE, script=inferred_types.check),
    Entry(True, inferred_types.UNCLEAR_TYPE, script=inferred_types.check),
    Entry(True, inferred_types.REDUNDANT_TYPE, script=inferred_types.check),
    Entry(True, file_header.TOOL_LINE, script=file_header.check),
    Entry(True, file_header.HEADER_ORDER, script=file_header.check),
    Entry(True, file_header.HEADER_SAME_LINE, script=file_header.check),
    Entry(True, file_header.STATIC_UNLOAD_ORDER, script=file_header.check),
    Entry(True, file_header.HEADER_DOC, script=file_header.check),
    Entry(True, code_order.PROPERTY_ORDER, script=code_order.check),
    Entry(True, code_order.METHOD_ORDER, script=code_order.check),
    Entry(True, code_order.ORDER_UNCLEAR, script=code_order.check),
    Entry(True, code_order.ORDER_LIST, script=code_order.check),
    Entry(True, code_order.PUBLIC_FIRST, script=code_order.check),
    Entry(True, blank_lines.BLANK_LINES, script=blank_lines.check),
    Entry(True, blank_lines.BLANK_LINES_INSIDE, script=blank_lines.check),
    Entry(True, blank_lines.LOGICAL_SECTIONS, script=blank_lines.check),
    Entry(True, member_variables.MEMBER_VARIABLE, script=member_variables.check),
    Entry(True, underscore_prefix.VIRTUAL_NAME, script=underscore_prefix.check),
    Entry(True, underscore_prefix.PRIVATE_NAME, script=underscore_prefix.check),
    Entry(True, inner_classes.INNER_CLASS_LINE, script=inner_classes.check),
    Entry(True, local_variables.LOCAL_VARIABLE, script=local_variables.check),
)

CUSTOM_RULES = RuleList(
    Entry(True, dead_code.DEAD_CODE, project=dead_code.check),
)

# Todas as linhas do índice, pelo nome da regra.
ENTRIES = {entry.rule.id: entry for entry in (*OFFICIAL_STYLE_GUIDE.entries, *CUSTOM_RULES.entries)}


def disable_rules(names: list[str]) -> None:
    """Desliga, só nesta execução, as regras com estes nomes, os `id` delas."""
    unknown = [name for name in names if name not in ENTRIES]
    if unknown:
        raise CheckError(
            f"o --disable-rules não conhece: {', '.join(unknown)}; "
            f"as regras são: {', '.join(sorted(ENTRIES))}"
        )
    for name in names:
        ENTRIES[name].enabled = False
