<template>
    <aside class="article-aside" aria-label="Навигация по материалу">
        <ArticleReadingTools
            v-if="canBookmark"
            :expanded="bookmarksExpanded"
            :bookmarks="bookmarks"
            :total="bookmarkTotal"
            :message="bookmarkMessage"
            @toggle="toggleBookmarks"
            @add="$emit('bookmark-add')"
            @jump="jumpBookmark"
            @remove="$emit('bookmark-remove', $event)"
            @clear="$emit('bookmark-clear')"
        />
        <div
            v-if="tocItems.length"
            class="article-aside__panel article-aside__toc"
            :class="{ 'is-expanded': expanded }"
            @keydown.esc.prevent.stop="closeToc"
        >
            <span class="article-aside__eyebrow article-aside__toc-title">В этом материале</span>
            <button
                ref="toggle"
                type="button"
                class="article-aside__toc-toggle"
                :aria-expanded="expanded"
                aria-controls="article-contents-nav"
                @click="toggleToc"
            >
                {{ expanded ? 'Закрыть оглавление' : 'Оглавление' }}
            </button>
            <nav id="article-contents-nav" ref="nav" aria-label="Оглавление статьи">
                <a
                    v-for="item in tocItems"
                    :key="item.id"
                    :href="'#' + encodeURIComponent(item.id)"
                    :aria-current="item.id === activeId ? 'location' : undefined"
                    :class="{ 'article-aside__subitem': item.level > 2 }"
                    :style="{ '--toc-depth': Math.min(item.level - 2, 3) }"
                    @click="navigate($event, item.id)"
                    >{{ item.title }}</a
                >
            </nav>
        </div>
        <div class="article-aside__panel article-aside__panel--context">
            <span class="article-aside__eyebrow">Библиотека Logos</span>
            <p>Изучайте смежные темы и материалы, сгруппированные по рубрикам.</p>
            <router-link class="text-link" :to="{ name: 'catalog' }">
                Каталог знаний <span aria-hidden="true">↗</span>
            </router-link>
        </div>
    </aside>
</template>

<script>
import ArticleReadingTools from './ArticleReadingTools.vue';
export default {
    name: 'ArticleAside',
    components: { ArticleReadingTools },
    props: {
        tocItems: { type: Array, default: () => [] },
        activeId: { type: String, default: '' },
        canBookmark: Boolean,
        bookmarks: { type: Array, default: () => [] },
        bookmarkTotal: Number,
        bookmarkMessage: String
    },
    emits: [
        'navigate',
        'bookmark-add',
        'bookmark-jump',
        'bookmark-remove',
        'bookmark-clear',
        'bookmark-open'
    ],
    data() {
        return { expanded: false, bookmarksExpanded: false };
    },
    watch: {
        activeId() {
            if (!this.$refs.toggle?.offsetWidth) this.revealCurrent();
        }
    },
    methods: {
        toggleBookmarks() {
            this.expanded = false;
            this.bookmarksExpanded = !this.bookmarksExpanded;
            if (this.bookmarksExpanded) this.$emit('bookmark-open');
        },
        jumpBookmark(entry) {
            this.bookmarksExpanded = false;
            this.$emit('bookmark-jump', entry);
        },
        currentLink() {
            const nav = this.$refs.nav;
            return nav?.querySelector('[aria-current="location"]') || nav?.querySelector('a');
        },
        revealCurrent() {
            const nav = this.$refs.nav;
            const link = this.currentLink();
            if (!nav || !link || !nav.clientHeight) return;
            const bounds = nav.getBoundingClientRect();
            const current = link.getBoundingClientRect();
            if (current.top < bounds.top) nav.scrollTop += current.top - bounds.top;
            else if (current.bottom > bounds.bottom)
                nav.scrollTop += current.bottom - bounds.bottom;
        },
        async toggleToc() {
            if (this.expanded) return this.closeToc();
            this.bookmarksExpanded = false;
            this.expanded = true;
            await this.$nextTick();
            this.revealCurrent();
            this.currentLink()?.focus({ preventScroll: true });
        },
        async closeToc() {
            if (!this.expanded) return;
            this.expanded = false;
            await this.$nextTick();
            this.$refs.toggle?.focus({ preventScroll: true });
        },
        navigate(event, id) {
            if (
                event.button !== 0 ||
                event.metaKey ||
                event.ctrlKey ||
                event.shiftKey ||
                event.altKey
            )
                return;
            event.preventDefault();
            this.expanded = false;
            this.$emit('navigate', id);
        }
    }
};
</script>
