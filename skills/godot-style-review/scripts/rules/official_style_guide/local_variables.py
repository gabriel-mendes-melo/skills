"""Seção "Local variables" do guia."""

from __future__ import annotations

from dataclasses import dataclass

from findings import Findings, Rule
from parser import Statement, Token, read_declaration, read_variable
from rules.utils.source_file import SourceFile

# variável local perto do primeiro uso
LOCAL_VARIABLE = Rule(
    "local-variable", "Local variables", "Declare local variables as close as possible"
)


def check(file: SourceFile, findings: Findings) -> None:
    for scope in file.class_scopes():
        # O corpo de uma variável são o `set` e o `get` dela.
        for member in scope.members:
            if member.kind in ("func", "var"):
                _check_body(file, member.statement, findings)


def _check_body(file: SourceFile, member: Statement, findings: Findings) -> None:
    body = _Body(member)
    moves = body.moves()
    if not moves:
        return
    solutions = _solutions(member, [body.name(statement) for statement, _ in moves])
    for statement, move in moves:
        name = body.name(statement)
        line, use, solution = name.line, move.first_use, solutions[id(name)]
        if body.is_fixed(statement):
            message = f"`{name.text}` só é usada a partir da linha {use.line}"
            findings.required(LOCAL_VARIABLE, line, message, solution)
            continue
        question = (
            f"`{name.text}` precisa ficar longe do primeiro uso, "
            f"na linha {use.line}, para não mudar o resultado?"
        )
        problem = f"`{name.text}` está longe do primeiro uso, na linha {use.line}"
        places = (file.place(statement.line, use.end_line),)
        findings.review(LOCAL_VARIABLE, line, question, problem, solution, places=places)


@dataclass
class _Move:
    """Para onde uma declaração deve descer."""

    before: Statement  # a instrução que fica logo depois dela
    first_use: Statement


@dataclass
class _Place:
    """Onde uma declaração fica depois que todas descem."""

    name: Token
    text: str
    names: list[Token]  # as que descem para o mesmo lugar, na ordem

    @property
    def order(self) -> str:
        return ", ".join(f"`{name.text}`" for name in self.names)


class _Body:
    """O corpo de um membro da classe, numa cópia em que as declarações podem mudar de lugar."""

    def __init__(self, member: Statement):
        self._kinds: dict[int, str] = {}
        self._names: dict[int, Token] = {}
        self._used: dict[int, set[str]] = {}
        self._fixed: dict[int, bool] = {}
        self.root = self._copy(member, None)

    def _copy(self, statement: Statement, parent: Statement | None) -> Statement:
        copy = Statement(parent, statement.base_line, statement.tokens)
        tokens = copy.tokens
        self._used[id(copy)] = {
            token.text
            for i, token in enumerate(tokens)
            if token.kind == "name" and (i == 0 or tokens[i - 1].text != ".")
        }
        declaration = read_declaration(statement)
        if declaration and declaration.name and declaration.kind in ("var", "const"):
            self._kinds[id(copy)] = declaration.kind
            self._names[id(copy)] = declaration.name
            variable = read_variable(tokens, declaration.keyword_index + 1, len(tokens))
            self._fixed[id(copy)] = _is_fixed(variable.value)
        copy.children = [self._copy(child, copy) for child in statement.children]
        return copy

    def name(self, statement: Statement) -> Token:
        return self._names[id(statement)]

    def is_declaration(self, statement: Statement) -> bool:
        return id(statement) in self._names

    def is_fixed(self, statement: Statement) -> bool:
        return self._fixed[id(statement)]

    def moves(self) -> list[tuple[Statement, _Move]]:
        """As variáveis que estão longe do primeiro uso, com o lugar certo de cada uma."""
        variables = [s for s in self.root.walk() if self._kinds.get(id(s)) == "var"]
        return [(s, move) for s in variables if (move := self._move(s))]

    def needed_by(self, name: Token) -> set[int]:
        """A variável e as que ela usa, direta ou indiretamente, pelo `id` do nome."""
        variables = [s for s in self.root.walk() if self._kinds.get(id(s)) == "var"]
        needed = {id(name)}
        for statement in reversed(variables):
            if id(self.name(statement)) in needed:
                used = self._used[id(statement)]
                needed |= {id(n) for s in variables if (n := self.name(s)).text in used}
        return needed

    def settle(self, movable: set[int]) -> dict[int, _Place]:
        """Desce as declarações até nenhuma destas estar longe do uso e diz onde cada uma ficou.

        Uma que desce pode deixar outra longe do uso, e por isso não basta um passo.
        """

        def moves() -> list[tuple[Statement, _Move]]:
            return [(s, move) for s, move in self.moves() if id(self.name(s)) in movable]

        # Uma acusada pode acabar no mesmo lugar, se for outra que sair de perto dela.
        moved = {id(s): s for s, _ in moves()}
        while found := moves():
            statement, move = found[-1]
            self.block(statement).remove(statement)
            block = self.block(move.before)
            block.insert(block.index(move.before), statement)
            statement.parent = move.before.parent
            moved[id(statement)] = statement
        return {id(self.name(s)): self._place(s, moved) for s in moved.values()}

    def _place(self, statement: Statement, moved: dict[int, Statement]) -> _Place:
        block = self.block(statement)
        first = last = block.index(statement)
        while first > 0 and id(block[first - 1]) in moved:
            first -= 1
        while id(block[last + 1]) in moved:
            last += 1
        text = f"logo antes da linha {block[last + 1].line}"
        if first > 0 and self.is_declaration(above := block[first - 1]):
            text = f"logo depois da de `{self.name(above).text}`, na linha {above.line}"
        names = [self.name(s) for s in block[first : last + 1]]
        return _Place(self.name(statement), text, names)

    @staticmethod
    def block(statement: Statement) -> list[Statement]:
        assert statement.parent is not None
        return statement.parent.children

    def _move(self, statement: Statement) -> _Move | None:
        """Para onde a variável deve descer. None se ela já estiver no lugar."""
        name = self.name(statement).text
        siblings = self.block(statement)
        after = siblings[siblings.index(statement) + 1 :]
        target = self._closest_use(after, name)
        if target is None or target is after[0]:
            return None
        # Entre as declarações logo acima do uso, a ordem é a do primeiro uso de cada uma. Senão,
        # a que desce deixaria uma delas longe do uso.
        block = self.block(target)
        end = start = block.index(target)
        while start > 0 and self.is_declaration(above := block[start - 1]):
            if above is statement:
                break
            start -= 1
        last = self._last_used_before(block[start:end], block[start:], name)
        is_only_declarations = target in after and block[start] is after[0]
        if is_only_declarations and last is None:
            return None
        before = block[start] if last is None else block[block.index(last) + 1]
        if is_only_declarations:
            target = next(s for s in _flattened(after) if self._uses(s, name))
        return _Move(before, target)

    def _closest_use(self, block: list[Statement], name: str) -> Statement | None:
        """A instrução antes da qual a variável poderia ser declarada, o mais perto do uso."""
        users = [s for s in block if self._uses_inside(s, name)]
        if not users:
            return None
        first = users[0]
        is_only = len(users) == 1 and not self._uses(first, name)
        if is_only and first.tokens[0].text in ("if", "elif", "else"):
            return self._closest_use(first.children, name)
        if is_only and first.tokens[0].text == "match":
            branches = [s for s in first.children if self._uses_inside(s, name)]
            if len(branches) == 1 and not self._uses(branches[0], name):
                return self._closest_use(branches[0].children, name)
        position = block.index(first)
        while position > 0 and block[position].tokens[0].text in ("elif", "else"):
            position -= 1
        return block[position]

    def _last_used_before(
        self, middle: list[Statement], after: list[Statement], name: str
    ) -> Statement | None:
        """A última declaração do meio cujo primeiro uso vem antes do primeiro uso da variável."""
        following = _flattened(after)
        first_use = next(i for i, s in enumerate(following) if self._uses(s, name))
        for statement in reversed(middle):
            other = self.name(statement).text
            start = following.index(statement) + 1
            if any(self._uses(s, other) for s in following[start:first_use]):
                return statement
        return None

    def _uses(self, statement: Statement, name: str) -> bool:
        return name in self._used[id(statement)]

    def _uses_inside(self, statement: Statement, name: str) -> bool:
        return any(self._uses(s, name) for s in (statement, *statement.walk()))


def _solutions(member: Statement, accused: list[Token]) -> dict[int, str]:
    """A solução de cada variável acusada, pelo `id` do nome.

    A resposta de uma pergunta pode ser que a variável fique onde está. Por isso, a solução de uma
    de valor fixo não conta com as perguntas, e a de uma pergunta não conta com as outras.
    """
    body = _Body(member)
    variables = [s for s in body.root.walk() if body.is_declaration(s)]
    fixed = {id(body.name(s)) for s in variables if body.is_fixed(s)}
    every = {id(body.name(s)) for s in variables}
    without_questions = _Body(member).settle(fixed)
    with_all = _Body(member).settle(every)

    solutions = {}
    for name in accused:
        if id(name) in fixed:
            places, others = without_questions, []
        else:
            needed = body.needed_by(name)
            places = _Body(member).settle(fixed | needed)
            others = [
                place
                for key, place in places.items()
                if key in needed
                and place.name is not name
                and (key not in without_questions or place.text != without_questions[key].text)
            ]
        solutions[id(name)] = _solution(places[id(name)], others, with_all, fixed)
    return solutions


def _solution(
    place: _Place, others: list[_Place], with_all: dict[int, _Place], fixed: set[int]
) -> str:
    text = f"mova a declaração para {place.text}"
    text += _order(place, with_all)
    if not others:
        return text
    others.sort(key=lambda other: other.name.line)
    moves = [
        f"`{other.name.text}`, da linha {other.name.line}, para "
        + ("o mesmo lugar" if other.text == place.text else other.text + _order(other, with_all))
        for other in others
    ]
    text += "; mova também " + "; ".join(moves)
    if any(id(other.name) not in fixed for other in others):
        text += "; só mova se nenhuma delas mudar o resultado"
    return text


def _order(place: _Place, with_all: dict[int, _Place]) -> str:
    """A ordem das que descem para o mesmo lugar, contando também as das outras perguntas."""
    full = with_all.get(id(place.name))
    if full and full.text == place.text and len(full.names) > len(place.names):
        place = full
    if len(place.names) == 1:
        return ""
    return f", nesta ordem entre as que descerem para lá: {place.order}"


def _flattened(block: list[Statement]) -> list[Statement]:
    return [x for s in block for x in (s, *s.walk())]


def _is_fixed(value: list[Token]) -> bool:
    """Diz se o valor é sempre o mesmo, em qualquer ponto da função. Vale também sem valor."""
    return all(
        token.kind in ("number", "string", "op") or token.text in ("true", "false", "null")
        for token in value
    )
