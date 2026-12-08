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
                data-navigation-tool="heading"
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="open('heading')"
            >
                Добавить заголовок раздела
            </button>
            <button
                data-navigation-tool="link"
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="open('link')"
            >
                Добавить внутреннюю ссылку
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
                        : mode === 'heading'
                        ? 'Заголовок раздела'
                        : mode === 'link'
                        ? 'Внутренняя ссылка'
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
            <template v-else-if="mode === 'heading'">
                <label>Текст заголовка <input v-model="title" maxlength="200" /></label>
                <label
                    >Якорь раздела <input v-model="target" maxlength="64" placeholder="chapter-1"
                /></label>
                <p>
                    Якорь должен быть уникальным. Начните со строчной латинской буквы; дальше можно
                    использовать буквы, цифры и дефисы.
                </p>
            </template>
            <template v-else-if="mode === 'link'">
                <label>Текст ссылки <input v-model="title" maxlength="200" /></label>
                <label>
                    <span id="editor-navigation-link-destination">Куда ведёт ссылка</span>
                    <select v-model="linkTo" aria-labelledby="editor-navigation-link-destination">
                        <option value="section">К разделу этой статьи</option>
                        <option value="article">К другой статье</option>
                    </select>
                </label>
                <label v-if="linkTo === 'section'">
                    <span id="editor-navigation-link-section">Раздел</span>
                    <select v-model="section" aria-labelledby="editor-navigation-link-section">
                        <option value="">Выберите раздел</option>
                        <option v-for="item in sections" :key="item.id" :value="item.id">
                            {{ item.title }} (#{{ item.id }})
                        </option>
                    </select>
                </label>
                <p v-if="linkTo === 'section' && !sections.length">
                    Сначала добавьте заголовок раздела с якорем.
                </p>
                <label v-if="linkTo === 'article'"
                    >Путь статьи
                    <input
                        v-model="target"
                        maxlength="250"
                        placeholder="/catalog/history/article"
                    />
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
                    :disabled="!markup"
                    @click="apply"
                >
                    {{ active ? 'Применить изменения блока' : 'Вставить блок в материал' }}
                </button>
                <button type="button" class="button button--outline" @click="close()">
                    Отмена
                </button>
            </div>
        </fieldset>
    </div>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue';
import ArticleContent from '@/components/article/ArticleContent.vue';
import {
    draftNavigationBlock,
    draftSectionOptions,
    editableBlockHtml,
    findEditableBlocks,
    readBlockSource
} from '@/domain/editor-blocks.mjs';

const props = defineProps({
    modelValue: { type: String, required: true },
    disabled: { type: Boolean, default: false }
});
const emit = defineEmits(['update:modelValue', 'editing-change', 'navigation-insert']);
const root = ref(null);
const mode = ref('');
const rows = ref([]);
const title = ref('');
const detail = ref('');
const sourceText = ref('');
const active = ref(null);
const error = ref('');
const target = ref('');
const section = ref('');
const linkTo = ref('section');
const sections = computed(() => draftSectionOptions(props.modelValue));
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
const markup = computed(() =>
    block.value
        ? editableBlockHtml(block.value)
        : draftNavigationBlock(
              mode.value,
              title.value,
              mode.value === 'link' && linkTo.value === 'section'
                  ? '#' + section.value
                  : target.value,
              props.modelValue
          )
);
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
    target.value = '';
    section.value = '';
    linkTo.value = 'section';
    emit('editing-change', true);
    nextTick(() => root.value?.querySelector('fieldset input, fieldset textarea')?.focus());
}
function close(restoreFocus = true) {
    const kind = mode.value;
    mode.value = '';
    error.value = '';
    emit('editing-change', false);
    if (restoreFocus && (kind === 'heading' || kind === 'link'))
        nextTick(() => root.value?.querySelector('[data-navigation-tool="' + kind + '"]')?.focus());
}
function apply() {
    const html = markup.value;
    if (!html) return;
    const current = props.modelValue;
    if (active.value) {
        const { start, source } = active.value;
        if (current.slice(start, start + source.length) !== source) {
            error.value = 'Исходный блок изменился. Откройте его заново.';
            return;
        }
        emit(
            'update:modelValue',
            current.slice(0, start) + html + current.slice(start + source.length)
        );
    } else {
        emit('update:modelValue', current + (current ? '\n\n' : '') + html);
    }
    const navigation = mode.value === 'heading' || mode.value === 'link';
    close(!navigation);
    if (navigation) emit('navigation-insert');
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
.block-panel textarea,
.block-panel select {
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
