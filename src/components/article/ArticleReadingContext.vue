<template>
    <div v-if="context">
        <section v-if="context.scripture?.length" class="article-sheet__bibliography">
            <h2>Библейские ссылки</h2>
            <div v-for="(row, i) in context.scripture" :key="i">
                <details v-if="row.verified && row.excerpt">
                    <summary>
                        {{ row.reference }}{{ row.translation ? ' — ' + row.translation : '' }}
                    </summary>
                    <blockquote>{{ row.excerpt }}</blockquote>
                    <router-link
                        v-if="row.source_id"
                        :to="{ name: 'source', params: { identifier: row.source_id } }"
                        >Источник</router-link
                    >
                </details>
                <p v-else>
                    {{ row.reference }}{{ row.translation ? ' — ' + row.translation : '' }}
                    <router-link
                        v-if="row.source_id"
                        :to="{ name: 'source', params: { identifier: row.source_id } }"
                        >Источник</router-link
                    >
                </p>
            </div>
        </section>
        <section v-if="context.patristic?.length" class="article-sheet__bibliography">
            <h2>Святоотеческие ссылки</h2>
            <ul>
                <li v-for="(row, i) in context.patristic" :key="i">
                    <router-link :to="{ name: 'source', params: { identifier: row.source_id } }">{{
                        sourceTitle(row.source_id)
                    }}</router-link>
                    — {{ row.locator }} ({{ row.mode === 'quote' ? 'прямая цитата' : 'пересказ' }})
                </li>
            </ul>
        </section>
        <section v-if="context.attachments?.length" class="article-sheet__bibliography">
            <h2>Приложения</h2>
            <ul>
                <li v-for="row in context.attachments" :key="row.asset_id">
                    <a :href="attachmentUrl(row.asset_id)" download>{{ row.name }}</a> ({{
                        row.mime_type
                    }}, {{ Math.ceil(row.size_bytes / 1024) }} КиБ)
                    <p v-if="row.description">{{ row.description }}</p>
                </li>
            </ul>
        </section>
    </div>
</template>
<script setup>
const props = defineProps({
    context: Object,
    slug: String,
    sources: { type: Array, default: () => [] }
});
function sourceTitle(id) {
    const source = props.sources.find(row => row.id === id);
    return source?.work_title || source?.description || 'Источник';
}
function attachmentUrl(id) {
    return (
        '/api/public/v1/sites/logos/publications/' +
        encodeURIComponent(props.slug) +
        '/attachments/' +
        encodeURIComponent(id)
    );
}
</script>
<style scoped>
summary {
    cursor: pointer;
    font-weight: 600;
    margin-block: 12px;
}
li,
blockquote {
    overflow-wrap: anywhere;
}
blockquote {
    margin-inline: 12px;
    white-space: pre-wrap;
}
</style>
