<template>
    <div v-if="relations" class="article-sheet__bibliography">
        <section v-if="relations.related_materials?.length">
            <h2>Связанные материалы</h2>
            <ul>
                <li v-for="row in relations.related_materials" :key="row.id">
                    <RouterLink :to="articleRoute(row)">{{ row.title }}</RouterLink>
                </li>
            </ul>
        </section>
        <section v-if="relations.cycle?.items?.length">
            <h2>{{ relations.cycle.title }}</h2>
            <ol>
                <li v-for="row in relations.cycle.items" :key="row.id">
                    <RouterLink :to="articleRoute(row)">{{ row.title }}</RouterLink>
                </li>
            </ol>
        </section>
        <section v-if="relations.terms?.length">
            <h2>Словарные термины</h2>
            <dl>
                <template v-for="row in relations.terms" :key="row.term"
                    ><dt>
                        <strong>{{ row.term }}</strong>
                    </dt>
                    <dd>{{ row.definition }}</dd></template
                >
            </dl>
            <RouterLink class="text-link" :to="{ name: 'dictionary' }"
                >Открыть словарь →</RouterLink
            >
        </section>
        <section v-if="relations.genealogy?.length">
            <h2>Церковная генеалогия</h2>
            <ul>
                <li v-for="row in relations.genealogy" :key="row.url">
                    <a :href="row.url" target="_blank" rel="noopener noreferrer"
                        >{{ row.label }} ↗</a
                    >
                </li>
            </ul>
            <p class="muted">Ссылки на отдельный исторический проект, подтверждённые редакцией.</p>
        </section>
    </div>
</template>
<script setup>
defineProps({ relations: Object });
const articleRoute = row => ({
    name: 'publication',
    params: { catName: row.category_slug || 'materials', slug: row.slug }
});
</script>
<style scoped>
section + section {
    margin-top: 1.2rem;
}
li,
dd {
    margin-bottom: 0.5rem;
}
dd {
    margin-left: 0;
}
</style>
