<template>
    <div class="article-sheet__reading">
        <!-- HTML публикации должен быть очищен на стороне API Логоса до передачи публичному API. -->
        <div ref="contentRoot" class="article-sheet__content" v-html="html"></div>
        <dialog
            ref="gallery"
            class="article-gallery"
            aria-label="Просмотр иллюстраций"
            @close="restoreGalleryFocus"
            @cancel="closeGallery"
        >
            <template v-if="galleryItems[galleryIndex]">
                <button class="button button--outline" type="button" @click="closeGallery">
                    Закрыть
                </button>
                <img :src="galleryItems[galleryIndex].src" :alt="galleryItems[galleryIndex].alt" />
                <p v-if="galleryItems[galleryIndex].caption">
                    {{ galleryItems[galleryIndex].caption }}
                </p>
                <div class="article-gallery-actions">
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="galleryIndex === 0"
                        @click="galleryIndex--"
                    >
                        Предыдущее
                    </button>
                    <span role="status">{{ galleryIndex + 1 }} / {{ galleryItems.length }}</span>
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="galleryIndex === galleryItems.length - 1"
                        @click="galleryIndex++"
                    >
                        Следующее
                    </button>
                </div>
            </template>
        </dialog>
    </div>
</template>

<script>
import { flowGraphTargets, footnoteSourceUrl } from '@/domain/editor-blocks.mjs';
import { safePublicImage } from '@/domain/public-media.mjs';
import { buildArticleToc } from '@/domain/toc.mjs';
import { decorateReadingQuotes } from '@/domain/reading-quotes.mjs';
export default {
    name: 'ArticleContent',
    props: { html: { type: String, default: '' } },
    data() {
        return { galleryItems: [], galleryIndex: 0, galleryTrigger: null };
    },
    mounted() {
        this.decorateArticleHtml();
    },
    watch: {
        html: { handler: 'decorateArticleHtml', flush: 'post' }
    },
    methods: {
        decorateArticleHtml() {
            decorateReadingQuotes(this.$refs.contentRoot);
            this.renderFlowGraphs();
            this.renderFootnotes();
            this.wrapWideTables();
            this.decorateImages();
        },
        decorateImages() {
            const root = this.$refs.contentRoot;
            if (!root) return;
            this.closeGallery();
            this.galleryItems = [];
            for (const img of root.querySelectorAll('img[src]')) {
                const src = img.getAttribute('src');
                if (!safePublicImage(src)) continue;
                const index = this.galleryItems.length;
                this.galleryItems.push({
                    src,
                    alt: img.alt || '',
                    caption: img.closest('figure')?.querySelector('figcaption')?.textContent || ''
                });
                if (img.nextElementSibling?.classList.contains('article-image-zoom')) continue;
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'article-image-zoom';
                button.setAttribute('aria-label', 'Увеличить изображение ' + (index + 1));
                button.textContent = 'Увеличить изображение';
                img.after(button);
                button.addEventListener('click', () => {
                    this.galleryIndex = index;
                    this.galleryTrigger = button;
                    this.$refs.gallery?.showModal();
                });
            }
        },
        restoreGalleryFocus() {
            this.galleryTrigger?.focus();
            this.galleryTrigger = null;
        },
        closeGallery() {
            if (this.$refs.gallery?.open) this.$refs.gallery.close();
        },
        wrapWideTables() {
            const tables = this.$refs.contentRoot?.querySelectorAll(
                'table[data-logos-block="table"]'
            );
            if (!tables) return;
            let number = 0;
            for (const table of tables) {
                const columns = table.tHead?.rows[0]?.cells.length || 0;
                if (columns < 5) continue;
                number++;
                if (table.parentElement.classList.contains('article-table-scroll')) continue;
                const wrapper = document.createElement('div');
                wrapper.className = 'article-table-scroll';
                wrapper.tabIndex = 0;
                wrapper.setAttribute('role', 'region');
                wrapper.setAttribute(
                    'aria-label',
                    'Широкая таблица ' + number + '. Горизонтальная прокрутка'
                );
                wrapper.style.setProperty('--article-table-columns', columns);
                table.before(wrapper);
                wrapper.append(table);
            }
        },
        renderFootnotes() {
            const root = this.$refs.contentRoot;
            if (!root || root.querySelector('.article-footnotes')) return;
            const definitions = new Map();
            for (const paragraph of root.querySelectorAll(':scope > p[id]')) {
                if (/^logos-section-note-[0-9a-f]{32}$/.test(paragraph.id))
                    definitions.set(paragraph.id, paragraph);
            }
            const notes = new Map();
            for (const marker of root.querySelectorAll('p sup > a[href^="#logos-section-note-"]')) {
                const id = marker.getAttribute('href').slice(1);
                const definition = definitions.get(id);
                const paragraph = marker.closest('p');
                if (!definition || definitions.has(paragraph.id) || marker.textContent !== '[*]')
                    continue;
                if (!notes.has(id)) notes.set(id, { definition, references: [] });
                notes.get(id).references.push({ marker, paragraph });
            }
            if (!notes.size) return;
            const section = document.createElement('section');
            section.className = 'article-footnotes';
            section.setAttribute('aria-label', 'Сноски');
            const heading = document.createElement('strong');
            heading.textContent = 'Сноски';
            const list = document.createElement('ol');
            section.append(heading, list);
            let number = 0;
            for (const [id, { definition, references }] of notes) {
                number++;
                const n = number;
                const entry = document.createElement('li');
                entry.id = id;
                entry.tabIndex = -1;
                const children = [...definition.childNodes];
                const source =
                    children.length === 3 &&
                    children[0].nodeType === Node.TEXT_NODE &&
                    children[1].nodeName === 'BR' &&
                    children[2].nodeType === Node.TEXT_NODE
                        ? footnoteSourceUrl(children[2].textContent)
                        : null;
                const noteText = source ? children[0].textContent : definition.textContent;
                const appendSource = element => {
                    if (!source) return;
                    const link = document.createElement('a');
                    link.href = source;
                    link.referrerPolicy = 'no-referrer';
                    link.textContent = 'Источник';
                    element.append(' ', link);
                };
                entry.append(document.createTextNode(noteText));
                appendSource(entry);
                definition.remove();
                list.append(entry);
                references.forEach(({ marker, paragraph }, index) => {
                    const suffix = id.slice('logos-section-'.length) + '-' + (index + 1);
                    marker.id = 'logos-ref-' + suffix;
                    marker.textContent = String(n);
                    marker.setAttribute('aria-label', 'Сноска ' + n);
                    marker.setAttribute('aria-expanded', 'false');

                    const aside = document.createElement('aside');
                    aside.id = 'logos-inline-' + suffix;
                    aside.className = 'article-footnotes__inline';
                    aside.hidden = true;
                    aside.textContent = n + '. ' + noteText;
                    appendSource(aside);
                    marker.setAttribute('aria-controls', aside.id);
                    paragraph.after(aside);

                    const goToEnd = document.createElement('a');
                    goToEnd.href = '#' + id;
                    goToEnd.textContent = 'К списку сносок';
                    goToEnd.addEventListener('click', event => {
                        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
                            return;
                        event.preventDefault();
                        entry.focus();
                    });
                    aside.append(' ', goToEnd);
                    marker.addEventListener('click', event => {
                        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
                            return;
                        event.preventDefault();
                        aside.hidden = !aside.hidden;
                        marker.setAttribute('aria-expanded', String(!aside.hidden));
                        if (
                            !aside.hidden &&
                            aside.getBoundingClientRect().bottom > window.innerHeight
                        )
                            aside.scrollIntoView({ block: 'nearest' });
                    });
                    const dismiss = event => {
                        if (event.key !== 'Escape' || aside.hidden) return;
                        event.preventDefault();
                        aside.hidden = true;
                        marker.setAttribute('aria-expanded', 'false');
                        marker.focus();
                    };
                    marker.addEventListener('keydown', dismiss);
                    aside.addEventListener('keydown', dismiss);

                    const back = document.createElement('a');
                    back.href = '#' + marker.id;
                    back.className = 'article-footnotes__back';
                    back.textContent = '↩';
                    back.setAttribute(
                        'aria-label',
                        'Вернуться к ссылке ' + (index + 1) + ' на сноску ' + n
                    );
                    back.addEventListener('click', event => {
                        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
                            return;
                        event.preventDefault();
                        marker.focus();
                    });
                    entry.append(' ', back);
                });
            }
            root.append(section);
        },
        renderFlowGraphs() {
            const lists = this.$refs.contentRoot?.querySelectorAll(
                'ol[data-logos-block="flow-graph"]'
            );
            if (!lists) return;
            for (const list of lists) {
                const rows = [...list.children];
                if (!rows.every(row => row.tagName === 'LI' && !row.querySelector('ol, ul')))
                    continue;
                const targets = flowGraphTargets(
                    list.getAttribute('data-logos-edges'),
                    rows.length
                );
                if (!targets || list.classList.contains('article-flow-graph')) continue;
                list.classList.add('article-flow-graph');
                rows.forEach((row, index) => {
                    const caption = document.createElement('span');
                    caption.className = 'article-flow-graph__next';
                    caption.textContent = targets[index].length
                        ? 'Далее → ' + targets[index].join(', ')
                        : 'Конец ветки';
                    row.append(caption);
                });
            }
        },
        buildToc() {
            return buildArticleToc(this.$refs.contentRoot);
        },
        goToSection(id) {
            const heading = Array.from(this.$refs.contentRoot.querySelectorAll('h2, h3')).find(
                element => element.id === id
            );
            if (!heading) return;
            if (!heading.hasAttribute('tabindex')) {
                heading.setAttribute('tabindex', '-1');
                heading.addEventListener('blur', () => heading.removeAttribute('tabindex'), {
                    once: true
                });
            }
            heading.focus({ preventScroll: true });
            heading.scrollIntoView({ block: 'center', behavior: 'instant' });
        }
    }
};
</script>

<style>
.article-image-zoom {
    display: block;
    border: 1px solid var(--color-border);
    background: none;
    color: var(--color-accent-dark);
    border-radius: 6px;
    padding: 0.4rem 0.65rem;
    min-height: 44px;
    margin: 0.5rem auto;
    max-width: 100%;
    cursor: zoom-in;
}
.article-image-zoom:focus-visible {
    outline: 2px solid currentColor;
}
.article-gallery {
    width: min(92vw, 72rem);
    max-height: 90vh;
    overflow: auto;
    border: 1px solid var(--color-border);
    border-radius: 12px;
    padding: 1rem;
}
.article-gallery::backdrop {
    background: rgba(0, 0, 0, 0.65);
}
.article-gallery img {
    display: block;
    margin: 1rem auto;
    max-width: 100%;
    max-height: 65vh;
    object-fit: contain;
}
.article-gallery-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
}
</style>
