<template>
    <div ref="tools" class="reader-tools" @keydown.esc="onEscape">
        <button
            ref="toggle"
            type="button"
            class="reader-tools__toggle"
            :aria-expanded="expanded"
            aria-controls="article-bookmarks"
            @click="$emit('toggle')"
        >
            <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.7"
            >
                <path d="M6 4h12v17l-6-4-6 4z" />
            </svg>
            Закладки<span v-if="bookmarks.length"> ({{ bookmarks.length }})</span>
        </button>
        <div class="reader-tools__panel-wrap" :class="{ 'is-expanded': expanded }">
            <div class="reader-tools__clip">
                <section
                    ref="panel"
                    id="article-bookmarks"
                    class="reader-tools__panel"
                    aria-label="Закладки статьи"
                    :inert="!expanded"
                    :aria-hidden="!expanded ? 'true' : undefined"
                >
                    <div class="reader-tools__heading">Место чтения</div>
                    <button
                        ref="addButton"
                        type="button"
                        class="reader-tools__add"
                        @click="$emit('add')"
                    >
                        + Поставить закладку
                    </button>
                    <p v-if="!bookmarks.length" class="reader-tools__note">
                        Пока нет закладок в этой статье.
                    </p>
                    <ul v-else class="reader-tools__list">
                        <li
                            v-for="(entry, index) in bookmarks"
                            :key="entry.anchor + ':' + entry.offset + ':' + entry.fraction"
                        >
                            <button
                                type="button"
                                class="reader-tools__jump"
                                @click="$emit('jump', entry)"
                            >
                                Закладка {{ index + 1 }} · {{ label(entry) }}
                            </button>
                            <button
                                type="button"
                                class="reader-tools__remove"
                                :aria-label="'Удалить закладку ' + (index + 1)"
                                @click="remove(entry)"
                            >
                                ×
                            </button>
                        </li>
                    </ul>
                    <p class="reader-tools__note">На этом устройстве, до 180 дней.</p>
                    <p v-if="message" class="reader-tools__notice" role="status">{{ message }}</p>
                    <div v-if="total && confirmClear" class="reader-tools__clear">
                        <p>Удалить все сохранённые места во всех статьях?</p>
                        <button type="button" @click="clearAll">Удалить все</button>
                        <button type="button" @click="confirmClear = false">Отмена</button>
                    </div>
                    <button
                        v-else-if="total"
                        type="button"
                        class="reader-tools__clear-link"
                        @click="confirmClear = true"
                    >
                        Очистить закладки на устройстве
                    </button>
                </section>
            </div>
        </div>
    </div>
</template>
<script>
import { fractionLabel } from '@/domain/reading-bookmarks.mjs';
export default {
    name: 'ArticleReadingTools',
    props: { expanded: Boolean, bookmarks: Array, total: Number, message: String },
    emits: ['toggle', 'close', 'add', 'jump', 'remove', 'clear'],
    data: () => ({ confirmClear: false }),
    watch: {
        expanded(value) {
            if (!value) this.confirmClear = false;
        }
    },
    mounted() {
        document.addEventListener('click', this.onOutsideClick, true);
    },
    beforeUnmount() {
        document.removeEventListener('click', this.onOutsideClick, true);
    },
    methods: {
        label: fractionLabel,
        onEscape(event) {
            if (!this.expanded) return;
            event.preventDefault();
            event.stopPropagation();
            this.$emit('close');
            this.$refs.toggle?.focus({ preventScroll: true });
        },
        async onOutsideClick(event) {
            if (!this.expanded || this.$refs.tools?.contains(event.target)) return;
            this.$emit('close');
            await this.$nextTick();
            // Background taps dismiss the panel. Do not steal focus from an
            // outside link, a TOC item or an image that opened its own dialog.
            const active = document.activeElement;
            if (!this.expanded && (active === document.body || this.$refs.panel?.contains(active)))
                this.$refs.toggle?.focus({ preventScroll: true });
        },
        async remove(entry) {
            this.$emit('remove', entry);
            await this.$nextTick();
            this.$refs.addButton?.focus({ preventScroll: true });
        },
        async clearAll() {
            this.confirmClear = false;
            this.$emit('clear');
            await this.$nextTick();
            this.$refs.addButton?.focus({ preventScroll: true });
        }
    }
};
</script>
