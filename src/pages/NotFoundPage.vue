<template>
    <main class="container article-page">
        <AsyncState
            type="empty"
            title="Страница не найдена"
            message="Проверьте адрес или вернитесь к каталогу."
        />
        <router-link class="text-link" :to="{ name: 'catalog' }">← Каталог знаний</router-link>
    </main>
</template>
<script setup>
import AsyncState from '@/components/ui/AsyncState.vue';
import { applyErrorSeo } from '@/seo';
applyErrorSeo('Страница не найдена');
</script>
