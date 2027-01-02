<template>
    <section class="readability-panel" aria-labelledby="readability-title">
        <h3 id="readability-title">Читабельность</h3>
        <p v-if="!ready" class="muted">Сохраните изменения для проверки точной редакции.</p>
        <p v-else-if="loading" role="status">Проверяем читабельность…</p>
        <div v-else-if="error || !report">
            <p class="muted" role="status">Проверка временно недоступна.</p>
            <button type="button" class="button button--outline" @click="$emit('reload')">
                Повторить проверку
            </button>
        </div>
        <template v-else>
            <p class="muted">
                Редакция {{ report.version }} · слов основного текста: {{ report.prose_words }} ·
                визуальных материалов: {{ report.visuals }} · самый длинный интервал:
                {{ report.max_visual_gap }} слов.
            </p>
            <p>
                Ориентир редакции: значимая иллюстрация, таблица или схема через 350–500 слов.
                Заголовки и абзацы облегчают чтение, но не заменяют визуализацию.
            </p>
            <p v-if="report.requires_review" role="status" class="readability-warning">
                Требуется явная редакционная проверка: интервал более 600 слов или неоднозначная
                разметка. Сохраняйте первоисточники без искусственных изменений, обосновав решение.
            </p>
            <p v-else-if="!report.issues.length" class="muted" role="status">
                Замечаний по текущим ориентирам нет.
            </p>
            <details v-if="report.issues.length" :open="report.requires_review || undefined">
                <summary>Замечания ({{ report.issues.length }})</summary>
                <ul class="readability-issues">
                    <li v-for="(item, index) in report.issues" :key="index">
                        <span
                            >{{ labels[item.code] || 'Проверьте фрагмент'
                            }}<template v-if="item.words"> · {{ item.words }} слов</template
                            ><template v-if="item.heading"> · {{ item.heading }}</template></span
                        >
                        <span v-if="item.start_word" class="muted"
                            >Слова {{ item.start_word }}–{{ item.end_word }}</span
                        >
                        <button
                            v-if="item.target"
                            type="button"
                            class="button button--outline"
                            @click="$emit('locate', item)"
                        >
                            К фрагменту
                        </button>
                    </li>
                </ul>
            </details>
            <div v-if="report.requires_review && mayReview" class="readability-reason">
                <label for="readability-reason">{{
                    reviewed
                        ? 'Дополнительное основание (необязательно, если проверка действительна)'
                        : 'Основание редакционного исключения *'
                }}</label>
                <textarea
                    id="readability-reason"
                    :value="reason"
                    maxlength="1000"
                    rows="3"
                    :disabled="!ready"
                    placeholder="Например: публикуем первоисточник без изменения текста"
                    @input="$emit('update:reason', $event.target.value)"
                ></textarea>
                <p class="muted">
                    Основание относится только к сохранённой редакции. Оно не изменяет статью и не
                    публикуется для читателей.
                </p>
            </div>
            <p v-if="report.requires_review && reviewed" class="muted" role="status">
                Основание проверки текущей утверждённой редакции сохранено в редакционной истории.
            </p>
        </template>
    </section>
</template>
<script setup>
defineProps({
    report: { type: Object, default: null },
    ready: { type: Boolean, default: false },
    loading: { type: Boolean, default: false },
    error: { type: Boolean, default: false },
    mayReview: { type: Boolean, default: false },
    reviewed: { type: Boolean, default: false },
    reason: { type: String, default: '' }
});
defineEmits(['reload', 'locate', 'update:reason']);
const labels = {
    visual_gap: 'Длинный интервал без значимой визуализации',
    long_paragraph: 'Длинный абзац',
    image_alt: 'У изображения нет содержательного альтернативного текста',
    image_caption: 'У изображения нет содержательной подписи',
    malformed_html: 'Разметка требует ручной проверки'
};
</script>
<style scoped>
.readability-panel {
    margin: 1rem 0;
    padding: 1rem;
    border: 1px solid currentColor;
    border-radius: 0.5rem;
    min-width: 0;
    overflow-wrap: anywhere;
}
.readability-panel h3 {
    margin-top: 0;
}
.readability-warning {
    font-weight: 600;
}
.readability-issues {
    display: grid;
    gap: 0.7rem;
    padding-left: 1rem;
}
.readability-issues li {
    display: grid;
    gap: 0.25rem;
    justify-items: start;
}
.readability-reason {
    display: grid;
    gap: 0.4rem;
    margin-top: 0.7rem;
}
.readability-reason textarea {
    max-width: 100%;
    width: 100%;
    box-sizing: border-box;
    font: inherit;
}
</style>
