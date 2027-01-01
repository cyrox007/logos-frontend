<template>
    <div ref="root" class="block-editor">
        <div v-if="!mode && !compact" class="block-tools">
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
                :data-editable-block="block.start"
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="open(block.kind, block)"
            >
                {{
                    block.kind === 'table'
                        ? 'Изменить таблицу'
                        : block.kind === 'flowGraph'
                        ? 'Изменить подписи схемы'
                        : 'Изменить выноску'
                }}
                {{ index + 1 }}
            </button>
        </div>
        <fieldset v-else-if="mode" class="block-panel" :disabled="disabled">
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
                        : mode === 'flowGraph'
                        ? 'Подписи шагов схемы'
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
            <template v-else-if="mode === 'flowGraph'">
                <p>Меняются только подписи. Нумерация шагов и переходы останутся прежними.</p>
                <label v-for="(node, index) in graphNodes" :key="node.id">
                    {{ 'Подпись шага ' + (index + 1) }}
                    <input v-model="node.title" maxlength="200" required />
                </label>
            </template>
            <template v-else-if="mode === 'heading'">
                <label>Текст заголовка <input v-model="title" maxlength="200" /></label>
                <label
                    >Якорь раздела <input v-model="target" maxlength="64" placeholder="chapter-1"
                /></label>
                <p v-if="duplicateAnchor" role="status">Такой якорь уже используется в статье.</p>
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
                <template v-if="linkTo === 'article'">
                    <p v-if="articleState === 'loading'" role="status">
                        Загружаем недавние публикации…
                    </p>
                    <label v-else-if="articleOptions.length">
                        Недавние опубликованные статьи
                        <select :value="target" @change="selectArticle($event.target.value)">
                            <option value="" disabled>Выберите статью</option>
                            <option
                                v-for="item in articleOptions"
                                :key="item.path"
                                :value="item.path"
                            >
                                {{ item.title }} · {{ item.category }}
                            </option>
                        </select>
                    </label>
                    <div v-else-if="articleState === 'error'" class="block-tools">
                        <p role="status">Не удалось загрузить список публикаций.</p>
                        <button
                            type="button"
                            class="button button--outline"
                            @click="articleRetry++"
                        >
                            Повторить загрузку списка
                        </button>
                    </div>
                    <p v-else-if="articleState === 'ready'" role="status">
                        Нет недавних публикаций с рубрикой.
                    </p>
                    <label>
                        Путь статьи
                        <input
                            v-model="target"
                            maxlength="250"
                            placeholder="/catalog/history/article"
                        />
                    </label>
                    <p>Если нужной статьи нет в списке, введите её путь вручную.</p>
                </template>
            </template>
            <template v-else>
                <p>
                    Вставьте одну таблицу GFM, выноску <code>&gt; [!NOTE]</code> или схему Mermaid
                    <code>flowchart TD</code> (в том числе с развилками).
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
import { computed, nextTick, ref, watch } from 'vue';
import PublicContentService from '@/API/PublicContentService';
import ArticleContent from '@/components/article/ArticleContent.vue';
import {
    draftArticleOptions,
    draftNavigationBlock,
    draftSectionOptions,
    editableBlockHtml,
    findEditableBlocks,
    hasDraftNavigationAnchor,
    readBlockSource
} from '@/domain/editor-blocks.mjs';

const props = defineProps({
    modelValue: { type: String, required: true },
    disabled: { type: Boolean, default: false },
    compact: { type: Boolean, default: false }
});
const emit = defineEmits([
    'update:modelValue',
    'editing-change',
    'navigation-insert',
    'return-focus'
]);
const root = ref(null);
const mode = ref('');
const rows = ref([]);
const graphNodes = ref([]);
const title = ref('');
const detail = ref('');
const sourceText = ref('');
const active = ref(null);
const error = ref('');
const target = ref('');
const section = ref('');
const linkTo = ref('section');
const articleOptions = ref([]);
const articleState = ref('');
const articleRetry = ref(0);
watch([mode, linkTo, articleRetry], async ([kind, destination], _previous, onCleanup) => {
    articleOptions.value = [];
    articleState.value = '';
    if (kind !== 'link' || destination !== 'article') return;
    let activeRequest = true;
    onCleanup(() => {
        activeRequest = false;
    });
    articleState.value = 'loading';
    try {
        const { data } = await PublicContentService.getPublications({ limit: 20 });
        if (!activeRequest) return;
        articleOptions.value = draftArticleOptions(data?.items);
        articleState.value = 'ready';
    } catch {
        if (activeRequest) articleState.value = 'error';
    }
});
function selectArticle(path) {
    const article = articleOptions.value.find(item => item.path === path);
    if (!article) return;
    target.value = article.path;
    if (!title.value.trim()) title.value = article.title.slice(0, 200);
}

const sections = computed(() => draftSectionOptions(props.modelValue));
const duplicateAnchor = computed(
    () =>
        mode.value === 'heading' &&
        target.value.trim() &&
        hasDraftNavigationAnchor(props.modelValue, target.value.trim())
);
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
    if (mode.value === 'flowGraph')
        return graphNodes.value.every(({ title }) => title.trim() && title.length <= 200)
            ? {
                  kind: 'flowGraph',
                  nodes: graphNodes.value.map(node => ({ ...node, title: node.title.trim() })),
                  edges: active.value.edges
              }
            : null;
    return mode.value === 'markdown'
        ? readBlockSource(sourceText.value, { allowBranching: true })
        : null;
});
const markup = computed(() =>
    duplicateAnchor.value
        ? null
        : block.value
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
    graphNodes.value = prior?.nodes?.map(node => ({ ...node })) || [];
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
    if (props.compact && restoreFocus) {
        nextTick(() => emit('return-focus'));
        return;
    }
    if (restoreFocus && kind === 'flowGraph') {
        const start = active.value.start;
        nextTick(() => root.value?.querySelector('[data-editable-block="' + start + '"]')?.focus());
    }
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
    const returnToBody = ['heading', 'link', 'flowGraph'].includes(mode.value);
    close(!returnToBody);
    if (returnToBody) emit('navigation-insert');
}
const menuItems = computed(() =>
    existing.value.map((block, index) => ({
        key: 'block-edit:' + block.start,
        label:
            (block.kind === 'table'
                ? 'Изменить таблицу'
                : block.kind === 'flowGraph'
                ? 'Изменить схему с развилками'
                : 'Изменить выноску') +
            ' ' +
            (index + 1)
    }))
);
defineExpose({
    menuItems,
    openTool(tool) {
        if (props.disabled || mode.value) return;
        if (['table', 'callout', 'markdown', 'heading', 'link'].includes(tool)) open(tool);
        else if (tool.startsWith('block-edit:')) {
            const block = existing.value.find(item => 'block-edit:' + item.start === tool);
            if (block) open(block.kind, block);
        }
    }
});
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
