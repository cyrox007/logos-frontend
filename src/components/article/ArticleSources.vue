<template>
    <section
        v-if="items.length"
        class="article-sheet__bibliography"
        aria-labelledby="bibliography-heading"
    >
        <span class="eyebrow">Для дальнейшего изучения</span>
        <h2 id="bibliography-heading">Источники и литература</h2>
        <ol>
            <li v-for="(item, index) in items" :key="item.id || index">
                <template v-if="typeof item === 'string'">{{ item }}</template>
                <template v-else>
                    {{ item.description }}
                    <router-link
                        v-if="item.id && item.work_title"
                        :to="{ name: 'source', params: { identifier: item.id } }"
                        >{{ item.work_title }}</router-link
                    >
                    <span v-if="item.work_author"> — {{ item.work_author.name }}</span
                    ><span v-if="item.edition"> — {{ item.edition }}</span>
                    <span v-if="item.archive_reference"> — {{ item.archive_reference }}</span>
                    <a
                        v-if="safeSourceUrl(item.url)"
                        :href="item.url"
                        rel="noopener noreferrer"
                        target="_blank"
                        >Документ</a
                    >
                </template>
            </li>
        </ol>
    </section>
</template>

<script>
import { safeSourceUrl } from '@/domain/publication.mjs';
export default {
    name: 'ArticleSources',
    props: { items: { type: Array, default: () => [] } },
    methods: { safeSourceUrl }
};
</script>
