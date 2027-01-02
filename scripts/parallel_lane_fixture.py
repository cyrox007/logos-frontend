"""Synthetic full-scale regression, not the author's article or exact lane distribution.

Known requirements: three figures, 36 logical source cells/nodes including
one shared top in figure 4, 21 literal arrows, two and three independent lanes.
The distribution here is illustrative, never a reconstruction of user text.
"""

TOPOLOGY = (
    (4, True, ((6, (1, 3, 5)), (5, (2, 4)))),
    (8, False, ((4, (2, 4)), (4, (2, 4)), (4, (2, 4)))),
    (9, False, ((6, (2, 3, 4, 5, 6)), (6, (2, 3, 4, 5, 6)))),
)


def full_scale_parallel(*, role=False):
    role_attr = ' role="list"' if role else ''
    result = []
    for number, shared, lanes in TOPOLOGY:
        figure = [f'<figure><figcaption>Синтетическая схема {number}</figcaption>']
        if shared:
            figure.append(f'<p><strong>Общий контроль {number}</strong></p>')
        figure.append(f'<ol data-logos-block="flow-lanes"{role_attr}>')
        for lane, (steps, arrows) in enumerate(lanes, 1):
            figure.append(f'<li><strong>Полоса {number}.{lane}</strong><ol data-logos-block="flow-lane"{role_attr}>')
            for step in range(1, steps + 1):
                arrow = '<b>↓</b> ' if step in arrows else ''
                figure.append(f'<li>{arrow}<strong>Узел {number}.{lane}.{step}</strong><p>Описание {number}.{lane}.{step}</p></li>')
            figure.append('</ol></li>')
        figure.append('</ol></figure>')
        result.append(''.join(figure))
    assert sum(shared + sum(steps for steps, _ in lanes) for _, shared, lanes in TOPOLOGY) == 36
    assert sum(len(arrows) for _, _, lanes in TOPOLOGY for _, arrows in lanes) == 21
    return ''.join(result)


def full_scale_labels():
    for number, shared, lanes in TOPOLOGY:
        if shared:
            yield f'Общий контроль {number}'
        for lane, (steps, arrows) in enumerate(lanes, 1):
            yield f'Полоса {number}.{lane}'
            for step in range(1, steps + 1):
                yield ('↓ ' if step in arrows else '') + f'Узел {number}.{lane}.{step}'
