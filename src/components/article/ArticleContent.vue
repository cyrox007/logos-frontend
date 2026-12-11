<template>
    <div class="article-sheet__reading">
        <!-- HTML публикации должен быть очищен на стороне JSInteractive до передачи публичному API. -->
        <div ref="contentRoot" class="article-sheet__content" v-html="html"></div>
    </div>
</template>

<script>
import { flowGraphTargets } from '@/domain/editor-blocks.mjs';
import { buildArticleToc } from '@/domain/toc.mjs';
export default {
    name: 'ArticleContent',
    props: { html: { type: String, default: '' } },
    mounted() {
        this.renderFlowGraphs();
    },
    watch: {
        html: { handler: 'renderFlowGraphs', flush: 'post' }
    },
    methods: {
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
