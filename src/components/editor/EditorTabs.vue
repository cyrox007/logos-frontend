<template>
    <nav class="editor-tabs" role="tablist" :aria-label="label">
        <button
            v-for="(tab, index) in tabs"
            :key="tab.id"
            :id="'editor-tab-' + tab.id"
            :ref="element => (tabElements[index] = element)"
            type="button"
            role="tab"
            :aria-selected="modelValue === tab.id"
            :aria-controls="'editor-panel-' + tab.id"
            :tabindex="modelValue === tab.id ? 0 : -1"
            @click="$emit('update:modelValue', tab.id)"
            @keydown="navigate($event, index)"
        >
            {{ tab.label }}
        </button>
    </nav>
</template>
<script setup>
import { nextTick } from 'vue';
const props = defineProps({
    tabs: { type: Array, required: true },
    modelValue: { type: String, required: true },
    label: { type: String, default: 'Разделы редактора материала' }
});
const emit = defineEmits(['update:modelValue']);
const tabElements = [];
async function navigate(event, index) {
    let next;
    if (event.key === 'ArrowRight') next = (index + 1) % props.tabs.length;
    else if (event.key === 'ArrowLeft') next = (index + props.tabs.length - 1) % props.tabs.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = props.tabs.length - 1;
    else return;
    event.preventDefault();
    emit('update:modelValue', props.tabs[next].id);
    await nextTick();
    tabElements[next]?.focus();
}
</script>
<style scoped>
.editor-tabs {
    display: flex;
    gap: 5px;
    padding: 5px;
    margin: 0 0 10px;
    overflow-x: auto;
    border: 1px solid var(--color-border);
    border-radius: 10px;
    background: #ecebe6;
}
.editor-tabs button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 38px;
    padding: 6px 12px;
    white-space: nowrap;
    border: 1px solid transparent;
    border-radius: 8px;
    background: transparent;
    color: var(--color-text-muted);
    font: inherit;
    font-size: 13px;
    font-weight: 650;
    cursor: pointer;
}
.editor-tabs button[aria-selected='true'] {
    background: var(--color-surface);
    border-color: #b9c9b9;
    color: var(--color-accent-dark);
    font-weight: 750;
}
@media (max-width: 980px) {
    .editor-tabs button {
        min-height: 44px;
    }
}
</style>
