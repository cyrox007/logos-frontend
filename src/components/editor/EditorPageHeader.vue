<template>
    <header class="editor-page-heading publication-list__header">
        <h1>{{ title }}</h1>
        <div v-if="$slots.actions || $slots.help" class="editor-page-heading__actions">
            <slot name="actions" />
            <details v-if="$slots.help" class="editor-page-heading__help">
                <summary>Справка</summary>
                <div class="editor-page-heading__help-content"><slot name="help" /></div>
            </details>
        </div>
    </header>
</template>
<script setup>
defineProps({ title: { type: String, required: true } });
</script>
<style scoped>
.editor-page-heading {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 6px 12px;
}
.editor-page-heading__actions {
    display: flex;
    min-width: 0;
    max-width: 100%;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: 6px;
}
.editor-page-heading__help {
    min-width: 0;
    max-width: 100%;
}
.editor-page-heading__help summary {
    display: list-item;
    width: fit-content;
    min-height: 36px;
    padding: 7px 12px;
    border: 1px solid var(--color-border);
    border-radius: 7px;
    color: var(--color-accent-dark);
    background: var(--color-surface);
    font-size: 13px;
    font-weight: 650;
    cursor: pointer;
    line-height: 20px;
}
.editor-page-heading__help[open] {
    flex: 1 1 100%;
}
.editor-page-heading__help-content {
    max-width: 60ch;
    padding: 6px 0;
    overflow-wrap: anywhere;
}
.editor-page-heading__help-content :deep(p) {
    margin: 4px 0;
    font-size: 14px;
}
@media (max-width: 980px) {
    .editor-page-heading__actions {
        justify-content: flex-start;
    }
    .editor-page-heading__help summary {
        min-height: 44px;
        padding-block: 11px;
    }
}
</style>
