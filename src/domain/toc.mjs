/**
 * Создание оглавления из H2–H6: повторяющиеся заголовки получают уникальные ID.
 * Авторский якорь сохраняется у первого заголовка; данные публикации в CMS не меняются.
 */
export const ARTICLE_HEADINGS = 'h2, h3, h4, h5, h6';

export function buildArticleToc(root) {
    if (!root) return [];

    const occupied = new Set(Array.from(root.querySelectorAll('[id]')).map(el => el.id));
    const used = new Set();
    return Array.from(root.querySelectorAll(ARTICLE_HEADINGS))
        .map(heading => {
            const title = (heading.textContent || '').trim();
            if (!title) return null;

            let id = heading.id;
            if (!id || used.has(id)) {
                const stem =
                    id ||
                    title
                        .toLocaleLowerCase('ru-RU')
                        .replace(/[^a-zа-яё0-9]+/gi, '-')
                        .replace(/^-|-$/g, '') ||
                    'razdel';

                id = stem;
                let suffix = 2;
                while (occupied.has(id)) id = `${stem}-${suffix++}`;

                heading.id = id;
                occupied.add(id);
            }

            used.add(id);
            return { id, title, level: Number(heading.tagName.slice(1)) };
        })
        .filter(Boolean);
}
