<template>
    <aside
        class="article-aside"
        :class="{ 'has-open-bookmarks': bookmarksExpanded, 'has-open-toc': expanded }"
        aria-label="Навигация по материалу"
    >
        <ArticleReadingTools
            v-if="canBookmark"
            :expanded="bookmarksExpanded"
            :bookmarks="bookmarks"
            :total="bookmarkTotal"
            :message="bookmarkMessage"
            @toggle="toggleBookmarks"
            @close="bookmarksExpanded = false"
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
                :aria-label="expanded ? 'Закрыть оглавление' : 'Оглавление'"
                aria-controls="article-contents-nav"
                @click="toggleToc"
            >
                {{ expanded ? 'Закрыть' : 'Оглавление' }}
            </button>
            <nav
                id="article-contents-nav"
                ref="nav"
                aria-label="Оглавление статьи"
                :inert="mobile && !expanded"
                :aria-hidden="mobile && !expanded ? 'true' : undefined"
            >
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
        return { expanded: false, bookmarksExpanded: false, mobile: false };
    },
    watch: {
        activeId() {
            if (!this.$refs.toggle?.offsetWidth) this.revealCurrent();
        }
    },
    mounted() {
        this.mobileQuery = window.matchMedia('(max-width: 950px)');
        this.updateMobile();
        this.mobileQuery.addEventListener('change', this.updateMobile);
    },
    beforeUnmount() {
        this.mobileQuery?.removeEventListener('change', this.updateMobile);
    },
    methods: {
        updateMobile() {
            const mobile = this.mobileQuery.matches;
            if (mobile && !this.mobile) {
                this.expanded = false;
                if (this.$refs.nav?.contains(document.activeElement))
                    this.$nextTick(() => this.$refs.toggle?.focus({ preventScroll: true }));
            }
            this.mobile = mobile;
        },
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
            // The browser may still be applying the visibility transition to
            // descendants after Vue has removed inert. Never focus a hidden link.
            for (let frame = 0; frame < 5 && this.expanded; frame++) {
                await new Promise(resolve => window.requestAnimationFrame(resolve));
                if (!this.expanded) return;
                const link = this.currentLink();
                if (
                    link &&
                    !link.closest('[inert]') &&
                    getComputedStyle(link).visibility === 'visible'
                ) {
                    this.revealCurrent();
                    link.focus({ preventScroll: true });
                    return;
                }
            }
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
