<template>
    <div class="article-sheet__reading">
        <!-- HTML публикации должен быть очищен на стороне API Логоса до передачи публичному API. -->
        <div ref="contentRoot" class="article-sheet__content" v-html="html"></div>
        <dialog
            ref="gallery"
            class="article-gallery"
            :class="{ 'article-gallery--closing': galleryClosing }"
            aria-label="Просмотр иллюстраций"
            @close="restoreGalleryFocus"
            @animationend.self="galleryAnimationEnd"
            @click.self="closeGallery"
            @cancel.prevent="closeGallery"
            @keydown="galleryKeydown"
        >
            <template v-if="galleryItems[galleryIndex]">
                <div class="article-gallery__top">
                    <button
                        ref="galleryClose"
                        class="article-gallery__control"
                        type="button"
                        aria-label="Закрыть"
                        autofocus
                        @click="closeGallery"
                    >
                        <svg
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            stroke-width="2"
                            stroke-linecap="round"
                            aria-hidden="true"
                        >
                            <path d="m6 6 12 12M18 6 6 18" />
                        </svg>
                    </button>
                </div>
                <div
                    class="article-gallery__stage"
                    @pointerdown="galleryPointerDown"
                    @pointerup="galleryPointerUp"
                    @pointercancel="cancelGalleryPointer"
                    @lostpointercapture="cancelGalleryPointer"
                >
                    <img
                        :key="galleryIndex"
                        :src="galleryItems[galleryIndex].src"
                        :alt="galleryItems[galleryIndex].alt"
                        draggable="false"
                    />
                </div>
                <div class="article-gallery__bottom">
                    <p
                        v-if="galleryItems[galleryIndex].caption"
                        ref="galleryCaption"
                        class="article-gallery__caption"
                        tabindex="0"
                        role="region"
                        aria-label="Подпись к изображению"
                    >
                        {{ galleryItems[galleryIndex].caption }}
                    </p>
                    <div class="article-gallery-actions">
                        <button
                            ref="galleryPrevious"
                            class="article-gallery__control"
                            type="button"
                            aria-label="Предыдущее изображение"
                            :disabled="galleryIndex === 0"
                            @click="moveGallery(-1)"
                        >
                            <svg
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                stroke-width="2"
                                stroke-linecap="round"
                                stroke-linejoin="round"
                                aria-hidden="true"
                            >
                                <path d="m15 6-6 6 6 6" />
                            </svg>
                        </button>
                        <span class="article-gallery__counter" role="status"
                            >{{ galleryIndex + 1 }} / {{ galleryItems.length }}</span
                        >
                        <button
                            ref="galleryNext"
                            class="article-gallery__control"
                            type="button"
                            aria-label="Следующее изображение"
                            :disabled="galleryIndex === galleryItems.length - 1"
                            @click="moveGallery(1)"
                        >
                            <svg
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                stroke-width="2"
                                stroke-linecap="round"
                                stroke-linejoin="round"
                                aria-hidden="true"
                            >
                                <path d="m9 6 6 6-6 6" />
                            </svg>
                        </button>
                    </div>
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
        return {
            galleryItems: [],
            galleryIndex: 0,
            galleryTrigger: null,
            galleryLock: null,
            galleryPointer: null,
            galleryClosing: false,
            galleryCloseTimer: null
        };
    },
    mounted() {
        this.decorateArticleHtml();
    },
    beforeUnmount() {
        clearTimeout(this.galleryCloseTimer);
        if (this.$refs.gallery?.open) this.$refs.gallery.close();
        this.releaseGalleryScroll(false);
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
            this.closeGallery(true);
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
                // An authored image link keeps its original navigation and is never
                // nested in a second interactive element. It remains in the sequence.
                if (img.closest('a, button')) continue;
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'article-image-zoom';
                button.setAttribute(
                    'aria-label',
                    'Увеличить изображение ' + (index + 1) + (img.alt ? ': ' + img.alt : '')
                );
                button.setAttribute('aria-haspopup', 'dialog');
                img.before(button);
                button.append(img);
                button.addEventListener('click', () => this.openGallery(index, button));
            }
        },
        openGallery(index, trigger) {
            const dialog = this.$refs.gallery;
            if (!dialog || dialog.open || !this.galleryItems[index]) return;
            this.galleryClosing = false;
            this.galleryIndex = index;
            this.galleryTrigger = trigger;
            this.lockGalleryScroll();
            try {
                dialog.showModal();
                this.$refs.galleryClose?.focus({ preventScroll: true });
            } catch {
                this.releaseGalleryScroll(true);
            }
        },
        lockGalleryScroll() {
            if (this.galleryLock) return;
            const body = document.body.style;
            const root = document.documentElement.style;
            const snapshot = (style, keys) =>
                keys.map(key => [key, style.getPropertyValue(key), style.getPropertyPriority(key)]);
            this.galleryLock = {
                x: window.scrollX,
                y: window.scrollY,
                width: window.innerWidth,
                triggerTop: this.galleryTrigger.getBoundingClientRect().top,
                body: snapshot(body, [
                    'position',
                    'top',
                    'left',
                    'width',
                    'overflow-x',
                    'overflow-y'
                ]),
                root: snapshot(root, ['overflow-x', 'overflow-y'])
            };
            body.setProperty('position', 'fixed');
            body.setProperty('top', -this.galleryLock.y + 'px');
            body.setProperty('left', -this.galleryLock.x + 'px');
            body.setProperty('width', '100%');
            body.setProperty('overflow-x', 'hidden');
            body.setProperty('overflow-y', 'hidden');
            root.setProperty('overflow-x', 'hidden');
            root.setProperty('overflow-y', 'hidden');
        },
        releaseGalleryScroll(restore) {
            const lock = this.galleryLock;
            const trigger = this.galleryTrigger;
            this.galleryLock = null;
            this.galleryTrigger = null;
            this.galleryPointer = null;
            if (!lock) return;
            const apply = (style, values) => {
                for (const [key, value, priority] of values) {
                    if (value) style.setProperty(key, value, priority);
                    else style.removeProperty(key);
                }
            };
            apply(document.body.style, lock.body);
            apply(document.documentElement.style, lock.root);
            if (!restore) return;
            // Rotate/reflow while the viewer is open: keep the original trigger in view.
            let top = lock.y;
            if (trigger?.isConnected && lock.width !== window.innerWidth) {
                const bounds = trigger.getBoundingClientRect();
                const header =
                    document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0;
                const visibleTop = Math.max(
                    header + 8,
                    Math.min(lock.triggerTop, window.innerHeight - bounds.height - 8)
                );
                top = window.scrollY + bounds.top - visibleTop;
            }
            if (trigger?.isConnected) trigger.focus({ preventScroll: true });
            window.scrollTo({ top, left: lock.x, behavior: 'instant' });
        },
        restoreGalleryFocus() {
            if (this.$refs.gallery?.open) return;
            clearTimeout(this.galleryCloseTimer);
            this.galleryCloseTimer = null;
            this.galleryClosing = false;
            this.$refs.gallery?.style.removeProperty('--article-gallery-close-opacity');
            this.releaseGalleryScroll(true);
        },
        finishGalleryClose() {
            if (this.$refs.gallery?.open) this.$refs.gallery.close();
            this.restoreGalleryFocus();
        },
        closeGallery(immediate = false) {
            if (
                !this.$refs.gallery?.open ||
                immediate === true ||
                window.matchMedia('(prefers-reduced-motion: reduce)').matches
            ) {
                this.finishGalleryClose();
                return;
            }
            if (this.galleryClosing) return;
            // Close from the current opacity even if the opening fade is still running.
            const dialog = this.$refs.gallery;
            dialog.style.setProperty(
                '--article-gallery-close-opacity',
                getComputedStyle(dialog).opacity
            );
            this.galleryClosing = true;
            // Keep the modal, inert background and scroll lock until the fade ends.
            // Timer is only a fallback if the animation event is missed.
            this.galleryCloseTimer = setTimeout(() => this.finishGalleryClose(), 240);
        },
        galleryAnimationEnd(event) {
            if (this.galleryClosing && event.animationName === 'article-gallery-out')
                this.finishGalleryClose();
        },
        moveGallery(delta) {
            if (this.galleryClosing) return;
            const next = this.galleryIndex + delta;
            if (next < 0 || next >= this.galleryItems.length) return;
            const focused = document.activeElement;
            this.galleryIndex = next;
            this.$nextTick(() => {
                if (!this.$refs.gallery?.open) return;
                if (this.$refs.galleryCaption) this.$refs.galleryCaption.scrollTop = 0;
                // A focused previous/next control can become disabled at the boundary.
                // Keep keyboard focus inside the modal in that case.
                if (focused === this.$refs.galleryPrevious && this.galleryIndex === 0) {
                    this.$refs.galleryNext?.focus({ preventScroll: true });
                } else if (
                    focused === this.$refs.galleryNext &&
                    this.galleryIndex === this.galleryItems.length - 1
                ) {
                    this.$refs.galleryPrevious?.focus({ preventScroll: true });
                }
            });
        },
        galleryKeydown(event) {
            if (event.key === 'Tab' && !event.altKey && !event.ctrlKey && !event.metaKey) {
                const controls = Array.from(
                    this.$refs.gallery.querySelectorAll('button:not([disabled]), [tabindex="0"]')
                );
                const first = controls[0];
                const last = controls[controls.length - 1];
                if (
                    first &&
                    last &&
                    ((event.shiftKey && document.activeElement === first) ||
                        (!event.shiftKey && document.activeElement === last))
                ) {
                    event.preventDefault();
                    (event.shiftKey ? last : first).focus({ preventScroll: true });
                }
                return;
            }
            if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
            if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
            event.preventDefault();
            this.moveGallery(event.key === 'ArrowLeft' ? -1 : 1);
        },
        galleryOutsideImage(event) {
            const img = event.currentTarget.querySelector('img');
            if (!img?.naturalWidth || !img.naturalHeight) return false;
            const r = img.getBoundingClientRect();
            const scale = Math.min(r.width / img.naturalWidth, r.height / img.naturalHeight);
            const w = img.naturalWidth * scale;
            const h = img.naturalHeight * scale;
            const x = r.left + (r.width - w) / 2;
            const y = r.top + (r.height - h) / 2;
            return (
                event.clientX < x ||
                event.clientX > x + w ||
                event.clientY < y ||
                event.clientY > y + h
            );
        },
        galleryPointerDown(event) {
            if (this.galleryClosing || !event.isPrimary || event.button !== 0) {
                this.galleryPointer = null;
                return;
            }
            this.galleryPointer = {
                id: event.pointerId,
                x: event.clientX,
                y: event.clientY,
                outside: this.galleryOutsideImage(event)
            };
            if (event.pointerType !== 'touch') return;
            try {
                event.currentTarget.setPointerCapture?.(event.pointerId);
            } catch {
                // Pointer capture can be unavailable after a native gesture has started.
            }
        },
        galleryPointerUp(event) {
            const start = this.galleryPointer;
            this.galleryPointer = null;
            if (!start || start.id !== event.pointerId || this.galleryClosing) return;
            const dx = event.clientX - start.x;
            const dy = event.clientY - start.y;
            if (
                Math.abs(dx) < 10 &&
                Math.abs(dy) < 10 &&
                start.outside &&
                this.galleryOutsideImage(event)
            ) {
                this.closeGallery();
            } else if (
                event.pointerType === 'touch' &&
                Math.abs(dx) >= 50 &&
                Math.abs(dx) > Math.abs(dy) * 1.4
            ) {
                this.moveGallery(dx < 0 ? 1 : -1);
            }
        },
        cancelGalleryPointer() {
            this.galleryPointer = null;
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
        goToReadabilityRegion(id) {
            if (!/^r[0-9]+$/.test(id || '')) return;
            const element = this.$refs.contentRoot?.querySelector(
                '[data-logos-readability="' + id + '"]'
            );
            if (!element) return;
            if (!element.hasAttribute('tabindex')) {
                element.setAttribute('tabindex', '-1');
                element.addEventListener('blur', () => element.removeAttribute('tabindex'), {
                    once: true
                });
            }
            element.focus({ preventScroll: true });
            element.scrollIntoView({ block: 'center', behavior: 'instant' });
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
.article-gallery {
    position: fixed;
    inset: 0;
    width: 100%;
    max-width: none;
    height: 100vh;
    height: 100dvh;
    max-height: none;
    margin: 0;
    border: 0;
    padding: max(4px, env(safe-area-inset-top)) max(4px, env(safe-area-inset-right))
        max(4px, env(safe-area-inset-bottom)) max(4px, env(safe-area-inset-left));
    background: #151817;
    color: #fff;
    overflow: hidden;
    overscroll-behavior: contain;
}
.article-gallery[open] {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr) auto;
    gap: 4px;
}
.article-gallery::backdrop {
    background: transparent;
}
.article-gallery[open] {
    animation: article-gallery-in 180ms ease-out both;
}
.article-gallery[open].article-gallery--closing {
    animation: article-gallery-out 180ms ease-in both;
}
@keyframes article-gallery-in {
    from {
        opacity: 0;
    }
    to {
        opacity: 1;
    }
}
@keyframes article-gallery-out {
    from {
        opacity: var(--article-gallery-close-opacity, 1);
    }
    to {
        opacity: 0;
    }
}
@media (prefers-reduced-motion: reduce) {
    .article-gallery[open],
    .article-gallery[open].article-gallery--closing {
        animation: none;
    }
}
.article-gallery__top {
    display: flex;
    justify-content: flex-end;
}
.article-gallery__stage {
    min-width: 0;
    min-height: 0;
    display: grid;
    place-items: center;
    touch-action: pan-y pinch-zoom;
    overflow: hidden;
}
.article-gallery__stage img {
    display: block;
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
    object-fit: contain;
    user-select: none;
    -webkit-user-drag: none;
}
.article-gallery__bottom {
    display: grid;
    justify-items: center;
    gap: 4px;
    min-width: 0;
}
.article-gallery__caption {
    width: min(100%, 72rem);
    max-height: min(18vh, 8rem);
    max-height: min(18dvh, 8rem);
    overflow: auto;
    overscroll-behavior: contain;
    overflow-wrap: anywhere;
    white-space: pre-line;
    padding: 2px 8px;
    text-align: center;
    font: 14px/1.45 var(--font-body);
    color: #e0e5e2;
}
.article-gallery-actions {
    display: grid;
    grid-template-columns: 44px auto 44px;
    justify-content: center;
    align-items: center;
    gap: 18px;
}
.article-gallery__control {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    min-width: 44px;
    min-height: 44px;
    padding: 0;
    border: 1px solid rgba(255, 255, 255, 0.32);
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.09);
    color: #fff;
    cursor: pointer;
    touch-action: manipulation;
}
.article-gallery__control svg {
    width: 24px;
    height: 24px;
}
.article-gallery__control:disabled {
    opacity: 0.35;
    cursor: default;
}
.article-gallery__control:focus-visible,
.article-gallery__caption:focus-visible {
    outline: 2px solid #fff;
    outline-offset: -3px;
}
.article-gallery__counter {
    font: 600 14px/1.3 var(--font-body);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}
</style>
