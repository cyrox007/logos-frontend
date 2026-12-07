<template>
    <div ref="root" class="block-editor">
        <div v-if="!mode" class="block-tools">
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="open('table')"
            >
                Добавить таблицу
            </button>
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="open('callout')"
            >
                Добавить выноску
            </button>
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="open('markdown')"
            >
                Вставить из Markdown
            </button>
            <button
                v-for="(block, index) in existing"
                :key="block.start"
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="open(block.kind, block)"
            >
                {{ block.kind === 'table' ? 'Изменить таблицу' : 'Изменить выноску' }}
                {{ index + 1 }}
            </button>
        </div>
        <fieldset v-else class="block-panel" :disabled="disabled">
            <legend>
                {{
                    mode === 'table'
                        ? 'Таблица'
                        : mode === 'callout'
                        ? 'Выноска'
                        : 'Вставка разметки'
                }}
            </legend>
            <template v-if="mode === 'table'">
                <div v-for="(row, r) in rows" :key="r" class="block-cells">
                    <label v-for="(_, c) in row" :key="c">
                        {{
                            r === 0
                                ? 'Заголовок столбца ' + (c + 1)
                                : 'Строка ' + r + ', столбец ' + (c + 1)
                        }}
                        <input v-model="rows[r][c]" maxlength="200" />
                    </label>
                </div>
                <div class="block-tools">
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="rows.length >= 21"
                        @click="rows.push(rows[0].map(() => ''))"
                    >
                        Добавить строку
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="rows[0].length >= 8"
                        @click="rows.forEach(row => row.push(''))"
                    >
                        Добавить столбец
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="rows.length <= 2"
                        @click="rows.pop()"
                    >
                        Убрать последнюю строку
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="rows[0].length <= 1"
                        @click="rows.forEach(row => row.pop())"
                    >
                        Убрать последний столбец
                    </button>
                </div>
            </template>
            <template v-else-if="mode === 'callout'">
                <label>Заголовок выноски <input v-model="title" maxlength="100" /></label>
                <label
                    >Текст выноски <textarea v-model="detail" maxlength="600" rows="3"></textarea>
                </label>
            </template>
            <template v-else>
                <p>
                    Вставьте одну таблицу GFM, выноску <code>&gt; [!NOTE]</code> или линейный блок
                    Mermaid <code>flowchart TD</code>.
                </p>
                <label
                    >Исходник блока
                    <textarea v-model="sourceText" maxlength="40000" rows="5"></textarea>
                </label>
                <p v-if="sourceText.trim() && !block" role="status">
                    Этот синтаксис не распознан. Публикация не изменится.
                </p>
            </template>
            <ArticleContent
                v-if="block"
                :html="editableBlockHtml(block)"
                aria-label="Предпросмотр блока"
            />
            <p v-if="error" role="alert">{{ error }}</p>
            <div class="block-tools">
                <button
                    type="button"
                    class="button button--primary"
                    :disabled="!block"
                    @click="apply"
                >
                    {{ active ? 'Применить изменения блока' : 'Вставить блок в материал' }}
                </button>
                <button type="button" class="button button--outline" @click="close">Отмена</button>
            </div>
        </fieldset>
    </div>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue';
import ArticleContent from '@/components/article/ArticleContent.vue';
import { editableBlockHtml, findEditableBlocks, readBlockSource } from '@/domain/editor-blocks.mjs';

const props = defineProps({
    modelValue: { type: String, required: true },
    disabled: { type: Boolean, default: false }
});
const emit = defineEmits(['update:modelValue', 'editing-change']);
const root = ref(null);
const mode = ref('');
const rows = ref([]);
const title = ref('');
const detail = ref('');
const sourceText = ref('');
const active = ref(null);
const error = ref('');
const existing = computed(() => findEditableBlocks(props.modelValue));
const block = computed(() => {
    if (mode.value === 'table')
        return rows.value[0]?.every(value => value.trim())
            ? { kind: 'table', rows: rows.value }
            : null;
    if (mode.value === 'callout')
        return title.value.trim() && detail.value.trim()
            ? { kind: 'callout', title: title.value, value: detail.value }
            : null;
    return mode.value === 'markdown' ? readBlockSource(sourceText.value) : null;
});
function open(kind, prior = null) {
    mode.value = kind;
    active.value = prior;
    rows.value = prior?.rows?.map(row => [...row]) || [
        ['', ''],
        ['', '']
    ];
    title.value = prior?.title || '';
    detail.value = prior?.value || '';
    sourceText.value = '';
    emit('editing-change', true);
    nextTick(() => root.value?.querySelector('fieldset input, fieldset textarea')?.focus());
}
function close() {
    mode.value = '';
    error.value = '';
    emit('editing-change', false);
}
function apply() {
    if (!block.value) return;
    const markup = editableBlockHtml(block.value),
        current = props.modelValue;
    if (active.value) {
        const { start, source } = active.value;
        if (current.slice(start, start + source.length) !== source) {
            error.value = 'Исходный блок изменился. Откройте его заново.';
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
</script>

<style scoped>
.block-editor,
.block-panel,
.block-panel label {
    display: grid;
    gap: 10px;
    min-width: 0;
}
.block-panel {
    border: 1px solid var(--color-border);
    border-radius: 12px;
    margin: 0;
    padding: 12px;
}
.block-tools,
.block-cells {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.block-cells label {
    flex: 1 1 110px;
}
.block-panel input,
.block-panel textarea {
    min-width: 0;
    width: 100%;
    padding: 8px;
    font: inherit;
    color: inherit;
    background: var(--color-surface-muted);
    border: 1px solid var(--color-border);
    border-radius: 8px;
}
</style>
