<template>
    <div ref="root" class="flow-editor">
        <div v-if="!steps.length && !compact" class="flow-editor__actions">
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                data-flow-add
                @click="open()"
            >
                Добавить схему
            </button>
            <button
                v-for="(block, index) in blocks"
                :key="block.start"
                type="button"
                class="button button--outline"
                :disabled="disabled"
                :data-flow-start="block.start"
                @click="open(block)"
            >
                Изменить схему {{ index + 1 }}: {{ block.steps[0].title }}
            </button>
        </div>
        <fieldset v-else-if="steps.length" :disabled="disabled" class="flow-editor__panel">
            <legend>Вертикальная схема</legend>
            <p class="muted">Карточки идут сверху вниз. Стрелки добавляются автоматически.</p>
            <div v-for="(step, index) in steps" :key="step.key" class="flow-editor__step">
                <label>
                    Заголовок шага {{ index + 1 }}
                    <input v-model="step.title" type="text" maxlength="100" />
                </label>
                <label>
                    Пояснение к шагу {{ index + 1 }}
                    <textarea v-model="step.description" rows="2" maxlength="300"></textarea>
                </label>
                <div class="flow-editor__actions">
                    <button
                        type="button"
                        class="button button--outline"
                        :aria-label="'Выше: шаг ' + (index + 1)"
                        :disabled="index === 0"
                        @click="move(index, -1)"
                    >
                        ↑ Выше
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :aria-label="'Ниже: шаг ' + (index + 1)"
                        :disabled="index === steps.length - 1"
                        @click="move(index, 1)"
                    >
                        ↓ Ниже
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :aria-label="'Удалить шаг ' + (index + 1)"
                        :disabled="steps.length <= 2"
                        @click="steps.splice(index, 1)"
                    >
                        Удалить
                    </button>
                </div>
            </div>
            <div class="flow-editor__actions">
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="steps.length >= 12"
                    @click="steps.push(withKey())"
                >
                    Добавить шаг
                </button>
                <button
                    type="button"
                    class="button button--primary"
                    :disabled="steps.some(step => !step.title.trim())"
                    @click="apply"
                >
                    {{ active ? 'Применить изменения' : 'Вставить в конец материала' }}
                </button>
                <button type="button" class="button button--outline" @click="close">Отмена</button>
            </div>
            <p v-if="error" role="alert">{{ error }}</p>
            <div class="article-sheet__content" aria-label="Предпросмотр схемы">
                <ol data-logos-block="flow" role="list">
                    <li v-for="(step, index) in steps" :key="step.key">
                        <strong>{{ step.title.trim() || 'Шаг ' + (index + 1) }}</strong>
                        <p v-if="step.description.trim()">{{ step.description.trim() }}</p>
                    </li>
                </ol>
            </div>
        </fieldset>
    </div>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue';
import {
    escapeBlockText as escapeText,
    decodeBlockText as decodeText
} from '@/domain/editor-blocks.mjs';

const props = defineProps({
    modelValue: { type: String, required: true },
    disabled: { type: Boolean, default: false },
    compact: { type: Boolean, default: false }
});
const emit = defineEmits(['update:modelValue', 'editing-change', 'return-focus']);
const root = ref(null);
const steps = ref([]);
const active = ref(null);
const error = ref('');
let nextKey = 0;
const withKey = (step = { title: '', description: '' }) => ({ ...step, key: ++nextKey });
const blocks = computed(() => {
    const found = [];
    // Only round-trip markup written by the block editor, never arbitrary HTML.
    for (const block of props.modelValue.matchAll(
        /<ol data-logos-block="flow">\n([\s\S]*?)\n<\/ol>/g
    )) {
        const rows = block[1]
            .split('\n')
            .map(line => line.match(/^<li><strong>([^<>]+)<\/strong>(?:<p>([^<>]*)<\/p>)?<\/li>$/));
        if (rows.length >= 2 && rows.length <= 12 && rows.every(Boolean))
            found.push({
                start: block.index,
                source: block[0],
                steps: rows.map(row => ({
                    title: decodeText(row[1]),
                    description: decodeText(row[2] || '')
                }))
            });
    }
    return found;
});
function open(block = null) {
    active.value = block;
    error.value = '';
    steps.value = block ? block.steps.map(withKey) : [withKey(), withKey()];
    emit('editing-change', true);
    nextTick(() => root.value?.querySelector('input')?.focus());
}
function close() {
    const start = active.value?.start;
    active.value = null;
    steps.value = [];
    error.value = '';
    emit('editing-change', false);
    if (props.compact) {
        nextTick(() => emit('return-focus'));
        return;
    }
    nextTick(() => {
        const edit =
            start === undefined
                ? null
                : root.value?.querySelector('[data-flow-start="' + start + '"]');
        (edit || root.value?.querySelector('[data-flow-add]'))?.focus();
    });
}
function move(index, delta) {
    const next = index + delta;
    if (next < 0 || next >= steps.value.length) return;
    [steps.value[index], steps.value[next]] = [steps.value[next], steps.value[index]];
}
function apply() {
    const rows = steps.value.map(step => {
        const title = escapeText(step.title.replace(/\s+/g, ' ').trim());
        const description = escapeText(step.description.replace(/\s+/g, ' ').trim());
        return (
            '<li><strong>' +
            title +
            '</strong>' +
            (description ? '<p>' + description + '</p>' : '') +
            '</li>'
        );
    });
    const markup = '<ol data-logos-block="flow">\n' + rows.join('\n') + '\n</ol>';
    const current = props.modelValue;
    if (active.value) {
        const { start, source } = active.value;
        if (current.slice(start, start + source.length) !== source) {
            error.value = 'Текст схемы изменился. Откройте её заново.';
            return;
        }
        emit(
            'update:modelValue',
            current.slice(0, start) + markup + current.slice(start + source.length)
        );
    } else {
        emit('update:modelValue', current + (current ? '\n\n' : '') + markup);
    }
    close();
}
const menuItems = computed(() =>
    blocks.value.map((block, index) => ({
        key: 'flow-edit:' + block.start,
        label: 'Изменить схему ' + (index + 1) + ': ' + block.steps[0].title
    }))
);
defineExpose({
    menuItems,
    openTool(tool) {
        if (props.disabled || steps.value.length) return;
        if (tool === 'flow') open();
        else {
            const block = blocks.value.find(item => 'flow-edit:' + item.start === tool);
            if (block) open(block);
        }
    }
});
</script>

<style scoped>
.flow-editor,
.flow-editor__panel,
.flow-editor__step,
.flow-editor__step label {
    display: grid;
    gap: 10px;
    min-width: 0;
}
.flow-editor__panel,
.flow-editor__step {
    padding: 12px;
    border: 1px solid var(--color-border);
    border-radius: 12px;
    margin: 0;
}
.flow-editor__step input,
.flow-editor__step textarea {
    min-width: 0;
    width: 100%;
    padding: 8px;
    font: inherit;
    color: inherit;
    background: var(--color-surface-muted);
    border: 1px solid var(--color-border);
    border-radius: 8px;
}
.flow-editor__step textarea {
    resize: vertical;
}
.flow-editor__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.flow-editor__actions button {
    overflow-wrap: anywhere;
    white-space: normal;
    max-width: 100%;
}
</style>
