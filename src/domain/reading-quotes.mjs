// Typography only, not a quotation verifier: recognize balanced guillemets
// immediately followed by a parenthesized Scripture-style reference with a
// known Russian book name/abbreviation. A title in guillemets or a generic
// bibliographic/footnote marker alone is not evidence of a direct quotation.
const BOOKS =
    /(?:Быт\.|Исх\.|Лев\.|Чис\.|Втор\.|Нав\.|Суд\.|Руф\.|[1-4]\s+Цар\.|[12]\s+Пар\.|Езд\.|Неем\.|Есф\.|Иов\.|Пс\.|Притч?\.|Еккл\.|Песн\.|Ис\.|Иер\.|Плач\.|Иез\.|Дан\.|Ос\.|Иоил\.|Ам\.|Авд\.|Ион\.|Мих\.|Наум\.|Авв\.|Соф\.|Агг\.|Зах\.|Мал\.|Тов\.|Иудиф\.|Прем\.|Сир\.|Вар\.|[1-3]\s+Мак\.|Мф\.|Мк\.|Лк\.|Ин\.|Деян\.|Иак\.|[12]\s+Пет\.|[1-3]\s+Ин\.|Иуд\.|Рим\.|[12]\s+Кор\.|Гал\.|Еф\.|Флп\.|Кол\.|[12]\s+Фес\.|[12]\s+Тим\.|Тит\.|Флм\.|Евр\.|Откр\.|Бытие|Исход|Псалтирь|Исаия|Иезекииль|Матфей|Марк|Лука|Иоанн|Деяния|Иаков|Римлянам|Откровение)/u;
const REFERENCE = new RegExp(
    `^\\s*\\(\\s*${BOOKS.source}\\s+[1-9]\\d{0,2}:[1-9]\\d{0,2}(?:\\s*[-–—]\\s*(?:[1-9]\\d{0,2}:)?[1-9]\\d{0,2})?\\s*\\)`,
    'u'
);
const MAX_INLINE_LENGTH = 1000;
const INLINE = new Set(['b', 'strong', 'i', 'em', 'u', 's']);
const CLASS = 'article-scripture-quote';

export function scriptureQuotationRanges(text) {
    const ranges = [];
    let depth = 0;
    let start = 0;
    for (let i = 0; i < text.length; i++) {
        if (text[i] === '«') {
            if (depth++ === 0) start = i;
        } else if (text[i] === '»' && depth && --depth === 0) {
            const end = i + 1;
            if (
                end - start <= MAX_INLINE_LENGTH &&
                text.slice(start + 1, i).trim() &&
                REFERENCE.test(text.slice(end, end + 100))
            ) {
                ranges.push({ start, end });
            }
        }
    }
    return ranges;
}

// Collect contiguous text within a direct body paragraph. Existing formatting
// elements are kept; links, code, notes, line breaks and any other structure
// interrupt a candidate. Never clone or rewrite HTML, alter attributes or
// move anchors. The only mutations are splitting text nodes and wrapping the
// exact quoted portions in inert display spans. This also keeps textContent,
// selection text and bookmark fingerprints unchanged.
export function decorateReadingQuotes(root) {
    if (!root) return;
    for (const paragraph of root.querySelectorAll(':scope > p')) {
        if (paragraph.id.startsWith('logos-section-note-')) continue;
        const runs = [];
        let run = { text: '', nodes: [] };
        const finish = () => {
            if (run.nodes.length) runs.push(run);
            run = { text: '', nodes: [] };
        };
        const collect = node => {
            if (node.nodeType === 3) {
                if (!node.data) return;
                const start = run.text.length;
                run.text += node.data;
                run.nodes.push({ node, start, end: run.text.length });
            } else if (node.nodeType === 1 && INLINE.has(node.localName)) {
                for (const child of node.childNodes) collect(child);
            } else {
                finish();
            }
        };
        for (const child of paragraph.childNodes) collect(child);
        finish();
        for (const { text, nodes } of runs) {
            const ranges = scriptureQuotationRanges(text);
            // Right to left: splitting a text node leaves its original prefix
            // intact for earlier non-overlapping ranges on the same node.
            let index = nodes.length - 1;
            for (const { start, end } of ranges.reverse()) {
                while (index >= 0 && nodes[index].start >= end) index--;
                for (let n = index; n >= 0 && nodes[n].end > start; n--) {
                    const entry = nodes[n];
                    const left = Math.max(start, entry.start) - entry.start;
                    const right = Math.min(end, entry.end) - entry.start;
                    if (right <= left) continue;
                    if (right < entry.node.length) entry.node.splitText(right);
                    const quoted = left ? entry.node.splitText(left) : entry.node;
                    const span = root.ownerDocument.createElement('span');
                    span.className = CLASS;
                    quoted.before(span);
                    span.append(quoted);
                }
            }
        }
    }
}
