<template>
    <div class="article-sheet__reading">
        <!-- HTML публикации должен быть очищен на стороне JSInteractive до передачи публичному API. -->
        <div ref="contentRoot" class="article-sheet__content" v-html="html"></div>
    </div>
</template>

<script>
import { buildArticleToc } from '@/domain/toc.mjs';
export default {
    name: 'ArticleContent',
    props: { html: { type: String, default: '' } },
    methods: {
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
