<template>
    <div class="visual-article-editor">
        <div ref="toolbar" class="visual-toolbar" role="toolbar" aria-label="Форматирование текста">
            <div class="visual-tools visual-desktop-tools">
                <button
                    type="button"
                    aria-label="Отменить"
                    title="Отменить (Ctrl+Z)"
                    :disabled="readonly || sourceMode || !undoable"
                    @mousedown.prevent
                    @click="undo"
                >
                    ↶
                </button>
                <button
                    type="button"
                    aria-label="Повторить"
                    title="Повторить (Ctrl+Shift+Z)"
                    :disabled="readonly || sourceMode || !redoable"
                    @mousedown.prevent
                    @click="redo"
                >
                    ↷
                </button>
            </div>
            <div class="visual-tools visual-desktop-tools">
                <select
                    aria-label="Стиль абзаца"
                    :disabled="locked || sourceMode"
                    :value="block"
                    @mousedown="remember"
                    @change="formatBlock($event.target.value)"
                >
                    <option value="p">Обычный текст</option>
                    <option v-for="level in [2, 3, 4, 5, 6]" :key="level" :value="'h' + level">
                        Заголовок {{ level }}
                    </option>
                    <option value="blockquote">Цитата</option>
                    <option value="pre">Код</option>
                </select>
            </div>
            <div class="visual-tools visual-desktop-tools">
                <button
                    v-for="tool in inlineTools"
                    :key="tool.command"
                    type="button"
                    :aria-label="tool.label"
                    :title="tool.label"
                    :aria-pressed="active[tool.command] || false"
                    :disabled="locked || sourceMode"
                    @mousedown.prevent
                    @click="command(tool.command)"
                >
                    <component :is="tool.tag">{{ tool.icon }}</component>
                </button>
            </div>
            <div class="visual-tools visual-desktop-tools">
                <button
                    type="button"
                    aria-label="Нумерованный список"
                    title="Нумерованный список"
                    :disabled="locked || sourceMode"
                    :aria-pressed="active.insertOrderedList || false"
                    @mousedown.prevent
                    @click="command('insertOrderedList')"
                >
                    1.
                </button>
                <button
                    type="button"
                    aria-label="Маркированный список"
                    title="Маркированный список"
                    :disabled="locked || sourceMode"
                    :aria-pressed="active.insertUnorderedList || false"
                    @mousedown.prevent
                    @click="command('insertUnorderedList')"
                >
                    •
                </button>
                <button
                    type="button"
                    aria-label="Вставить ссылку"
                    title="Вставить внутреннюю ссылку"
                    :disabled="locked || sourceMode"
                    @mousedown.prevent
                    @click="openLink"
                >
                    🔗
                </button>
                <button
                    type="button"
                    aria-label="Удалить ссылку"
                    title="Удалить ссылку"
                    :disabled="locked || sourceMode"
                    @mousedown.prevent
                    @click="command('unlink')"
                >
                    ×🔗
                </button>
                <button
                    type="button"
                    aria-label="Очистить форматирование"
                    title="Очистить форматирование"
                    :disabled="locked || sourceMode"
                    @mousedown.prevent
                    @click="command('removeFormat')"
                >
                    Tₓ
                </button>
            </div>
            <div class="visual-tools visual-mobile-format">
                <button
                    ref="formatTrigger"
                    type="button"
                    aria-label="Формат"
                    title="Форматирование"
                    :aria-controls="instancePrefix + 'visual-format-menu'"
                    :aria-expanded="formatOpen"
                    :aria-pressed="Object.values(active).some(Boolean)"
                    :disabled="locked || sourceMode"
                    @mousedown.prevent
                    @click="toggleFormat"
                    @keydown.esc.prevent="closeFormat"
                >
                    Aa ▾
                </button>
            </div>
            <div
                v-if="formatOpen"
                ref="formatMenu"
                :id="instancePrefix + 'visual-format-menu'"
                class="visual-insert-menu visual-format-menu"
                :style="popupStyle"
                role="group"
                aria-label="Форматирование текста"
                @keydown.esc.prevent.stop="closeFormat"
            >
                <div class="visual-insert-group">
                    <strong>Действия</strong>
                    <button type="button" :disabled="!undoable" @click="mobileHistory('undo')">
                        <span aria-hidden="true">↶</span>Отменить
                    </button>
                    <button type="button" :disabled="!redoable" @click="mobileHistory('redo')">
                        <span aria-hidden="true">↷</span>Повторить
                    </button>
                </div>
                <div class="visual-insert-group">
                    <strong>Абзац</strong>
                    <select
                        aria-label="Стиль абзаца"
                        :value="block"
                        @change="mobileBlock($event.target.value)"
                    >
                        <option value="p">Обычный текст</option>
                        <option v-for="level in [2, 3, 4, 5, 6]" :key="level" :value="'h' + level">
                            Заголовок {{ level }}
                        </option>
                        <option value="blockquote">Цитата</option>
                        <option value="pre">Код</option>
                    </select>
                    <button
                        type="button"
                        :aria-pressed="active.insertOrderedList || false"
                        @click="mobileCommand('insertOrderedList')"
                    >
                        <span aria-hidden="true">1.</span>Нумерованный список
                    </button>
                    <button
                        type="button"
                        :aria-pressed="active.insertUnorderedList || false"
                        @click="mobileCommand('insertUnorderedList')"
                    >
                        <span aria-hidden="true">•</span>Маркированный список
                    </button>
                </div>
                <div class="visual-insert-group">
                    <strong>Текст</strong>
                    <button
                        v-for="tool in inlineTools"
                        :key="tool.command"
                        type="button"
                        :aria-pressed="active[tool.command] || false"
                        @click="mobileCommand(tool.command)"
                    >
                        <span aria-hidden="true"
                            ><component :is="tool.tag">{{ tool.icon }}</component></span
                        >{{ tool.label }}
                    </button>
                    <button type="button" @click="mobileLink">
                        <span aria-hidden="true">↗</span>Вставить ссылку
                    </button>
                    <button type="button" @click="mobileCommand('unlink')">
                        <span aria-hidden="true">×</span>Удалить ссылку
                    </button>
                    <button type="button" @click="mobileCommand('removeFormat')">
                        <span aria-hidden="true">Tₓ</span>Очистить форматирование
                    </button>
                </div>
            </div>
            <div class="visual-tools">
                <button
                    ref="insertTrigger"
                    type="button"
                    aria-label="Вставить"
                    :aria-controls="instancePrefix + 'visual-insert-menu'"
                    :aria-expanded="insertOpen"
                    :disabled="toolLocked || !blockEnabled"
                    @mousedown.prevent
                    @click="toggleInsert"
                    @keydown.esc.prevent="closeInsert"
                >
                    ＋ Вставить ▾
                </button>
                <button
                    type="button"
                    aria-label="Сноска"
                    title="Вставить или изменить сноску"
                    :disabled="toolLocked || !noteEnabled"
                    @mousedown.prevent
                    @click="emit('tool', 'note')"
                >
                    [*]
                </button>
            </div>
            <div
                v-if="insertOpen"
                :id="instancePrefix + 'visual-insert-menu'"
                ref="insertMenu"
                class="visual-insert-menu"
                :style="popupStyle"
                role="group"
                aria-label="Вставка в материал"
                @keydown.esc.prevent.stop="closeInsert"
            >
                <div v-for="group in insertGroups" :key="group.label" class="visual-insert-group">
                    <strong>{{ group.label }}</strong>
                    <button
                        v-for="item in group.items"
                        :key="item.key"
                        type="button"
                        :disabled="item.disabled"
                        @click="chooseInsert(item.key)"
                    >
                        <span aria-hidden="true">{{ item.icon }}</span
                        >{{ item.label }}
                    </button>
                </div>
            </div>
            <div class="visual-tools visual-mode">
                <button
                    type="button"
                    :aria-pressed="sourceMode"
                    aria-label="HTML-исходник"
                    title="HTML-исходник"
                    @mousedown.prevent
                    @click="toggleSource"
                >
                    &lt;/&gt;
                </button>
            </div>
        </div>
        <div v-if="linkOpen" class="visual-link-panel">
            <label :for="instancePrefix + 'visual-link-target'">Внутренняя ссылка</label>
            <input
                :id="instancePrefix + 'visual-link-target'"
                ref="linkInput"
                v-model="linkTarget"
                placeholder="#раздел или /catalog/рубрика/статья"
                @keydown.enter.prevent="applyLink"
                @keydown.esc.prevent="closeLink"
            />
            <button type="button" :disabled="!validLink || locked" @click="applyLink">
                Вставить
            </button>
            <button type="button" @click="closeLink">Отмена</button>
        </div>
        <p v-if="legacy && !sourceMode" class="visual-warning" role="status">
            В исходнике есть разметка вне визуального редактора. Безопасный просмотр не меняет
            исходный текст; для его исправления откройте HTML-исходник.
        </p>
        <p v-if="invalidSource" class="visual-warning" role="alert">
            HTML содержит недопустимую или неполную разметку. Исправьте исходник перед сохранением.
        </p>
        <textarea
            v-if="sourceMode"
            :id="instancePrefix + 'editor-body-source'"
            ref="sourceInput"
            class="visual-source"
            aria-label="HTML-исходник текста"
            :value="modelValue"
            :readonly="readonly"
            spellcheck="false"
            @input="sourceChanged"
            @blur="onBlur"
        />
        <div
            v-show="!sourceMode"
            :id="instancePrefix + 'editor-body'"
            ref="surface"
            class="visual-surface"
            role="textbox"
            aria-label="Текст"
            aria-multiline="true"
            :aria-readonly="locked"
            :contenteditable="locked ? 'false' : 'true'"
            tabindex="0"
            spellcheck="true"
            @input="onInput"
            @paste.prevent="paste"
            @drop.prevent
            @blur="onBlur"
            @keydown="onKey"
            @beforeinput="beforeInput"
            @click="onClick"
            @keyup="remember"
            @mouseup="remember"
            @focus="refreshTools"
        ></div>
    </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import {
    decorateEditor,
    editorBoundary,
    editorNeedsNormalization,
    prepareEditorHtml,
    safeEditorHref,
    serializeEditor,
    translateEditorOffset
} from '@/domain/editor-html.mjs';
import { escapeBlockText } from '@/domain/editor-blocks.mjs';
const props = defineProps({
    modelValue: { type: String, default: '' },
    instancePrefix: { type: String, default: '' },
    readonly: Boolean,
    blockEnabled: Boolean,
    mediaEnabled: Boolean,
    allowImages: { type: Boolean, default: true },
    noteEnabled: Boolean,
    invalidSource: Boolean,
    existingTools: { type: Array, default: () => [] }
});
const emit = defineEmits(['update:modelValue', 'blur', 'tool', 'source-invalid']);
const surface = ref(null),
    sourceInput = ref(null),
    sourceMode = ref(false),
    legacy = ref(false);
const linkOpen = ref(false),
    linkTarget = ref(''),
    linkInput = ref(null);
const block = ref('p'),
    active = ref({});
const undoable = ref(false),
    redoable = ref(false);
const locked = computed(() => props.readonly || legacy.value);
const toolbar = ref(null),
    popupStyle = ref({});
function positionPopup() {
    if (!toolbar.value) return;
    const rect = toolbar.value.getBoundingClientRect();
    const below = window.innerHeight - rect.bottom - 8,
        above = rect.top - 8;
    const useAbove = below < 240 && above > below;
    popupStyle.value = {
        top: useAbove ? 'auto' : '100%',
        bottom: useAbove ? '100%' : 'auto',
        maxHeight: Math.max(120, Math.min(440, useAbove ? above : below)) + 'px'
    };
}
const toolLocked = computed(() => props.readonly || (!sourceMode.value && legacy.value));
const insertOpen = ref(false),
    insertTrigger = ref(null),
    insertMenu = ref(null);
const insertGroups = computed(() => [
    {
        label: 'Структура',
        items: [
            { key: 'heading', label: 'Заголовок раздела', icon: 'H' },
            { key: 'link', label: 'Внутренняя ссылка', icon: '↗' }
        ]
    },
    {
        label: 'Вставки',
        items: [
            { key: 'table', label: 'Таблица', icon: '▦' },
            { key: 'flow', label: 'Вертикальная схема', icon: '⇣' },
            { key: 'callout', label: 'Выноска', icon: '❞' },
            { key: 'media', label: 'Изображение', icon: '▧', disabled: !props.mediaEnabled }
        ]
    },
    {
        label: 'Импорт',
        items: [{ key: 'markdown', label: 'Блок из Markdown / Mermaid', icon: 'M↓' }]
    },
    ...(props.existingTools.length
        ? [
              {
                  label: 'Изменить блок',
                  items: props.existingTools.map(item => ({ ...item, icon: '✎' }))
              }
          ]
        : [])
]);
function toggleInsert() {
    if (insertOpen.value) {
        closeInsert();
        return;
    }
    if (toolLocked.value || !props.blockEnabled) return;
    remember();
    closeFormat(false);
    positionPopup();
    insertOpen.value = true;
    nextTick(() => insertMenu.value?.querySelector('button:not(:disabled)')?.focus());
}
function closeInsert(restoreFocus = true) {
    insertOpen.value = false;
    if (restoreFocus) nextTick(() => insertTrigger.value?.focus({ preventScroll: true }));
}
function chooseInsert(tool) {
    if (toolLocked.value) return;
    closeInsert(false);
    emit('tool', tool);
}
function outsideInsert(event) {
    if (
        insertOpen.value &&
        !insertMenu.value?.contains(event.target) &&
        !insertTrigger.value?.contains(event.target)
    )
        closeInsert(false);
}
function focusInsert() {
    insertTrigger.value?.focus({ preventScroll: true });
}
const formatOpen = ref(false),
    formatTrigger = ref(null),
    formatMenu = ref(null);
function toggleFormat() {
    if (formatOpen.value) {
        closeFormat();
        return;
    }
    if (locked.value || sourceMode.value) return;
    remember();
    closeInsert(false);
    positionPopup();
    formatOpen.value = true;
    nextTick(() => formatMenu.value?.querySelector('button:not(:disabled), select')?.focus());
}
function closeFormat(restoreFocus = true) {
    formatOpen.value = false;
    if (restoreFocus) nextTick(() => formatTrigger.value?.focus({ preventScroll: true }));
}
function outsideFormat(event) {
    if (
        formatOpen.value &&
        !formatMenu.value?.contains(event.target) &&
        !formatTrigger.value?.contains(event.target)
    )
        closeFormat(false);
}
function mobileCommand(name) {
    closeFormat(false);
    command(name);
}
function mobileHistory(direction) {
    closeFormat(false);
    history(direction);
}
function mobileBlock(value) {
    closeFormat(false);
    formatBlock(value);
}
function mobileLink() {
    closeFormat(false);
    openLink();
}
const validLink = computed(() => safeEditorHref(linkTarget.value.trim()));
const inlineTools = [
    { command: 'bold', label: 'Полужирный', tag: 'strong', icon: 'B' },
    { command: 'italic', label: 'Курсив', tag: 'em', icon: 'I' },
    { command: 'underline', label: 'Подчёркнутый', tag: 'u', icon: 'U' },
    { command: 'strikeThrough', label: 'Зачёркнутый', tag: 's', icon: 'S' },
    { command: 'subscript', label: 'Нижний индекс', tag: 'span', icon: 'x₂' },
    { command: 'superscript', label: 'Верхний индекс', tag: 'span', icon: 'x²' }
];
let savedRange = null,
    retainedSelection = null,
    beforeEditSelection = null,
    current = props.modelValue,
    undoStack = [],
    redoStack = [];
let composing = false;
function updateHistory() {
    undoable.value = !!undoStack.length;
    redoable.value = !!redoStack.length;
}
function pushHistory(stack, value, offsets = null) {
    stack.push({ value, offsets });
    while (
        stack.length > 40 ||
        stack.reduce((n, item) => n + item.value.length, 0) > 4 * 1024 * 1024
    )
        stack.shift();
}
function resetHistory() {
    undoStack = [];
    redoStack = [];
    savedRange = null;
    retainedSelection = null;
    beforeEditSelection = null;
    updateHistory();
}
function parsedSource(value) {
    const result = prepareEditorHtml(value, { allowImages: props.allowImages });
    const canonical = serializeEditor(result.fragment).source;
    return {
        fragment: result.fragment,
        valid:
            !result.changed &&
            (value === canonical || translateEditorOffset(value, canonical, 0) !== null)
    };
}
function load(value) {
    const result = parsedSource(value);
    surface.value.replaceChildren(result.fragment);
    decorateEditor(surface.value);
    // Browser repairs (e.g. missing table wrappers/unbalanced tags) cannot
    // silently rewrite the stored document merely by opening or typing.
    legacy.value = !result.valid;
    savedRange = null;
    retainedSelection = null;
    beforeEditSelection = null;
}
function change(value, rememberPrevious = true) {
    if (value === current) {
        beforeEditSelection = null;
        return;
    }
    if (rememberPrevious) {
        pushHistory(undoStack, current, beforeEditSelection);
        redoStack = [];
    }
    beforeEditSelection = null;
    current = value;
    updateHistory();
    emit('update:modelValue', value);
}
// Only the parent's explicit local tool command may extend visual history.
// Arbitrary prop changes remain authoritative loads and never receive this
// treatment, even if they happen to have identical editorial HTML.
function applyLocalTransaction(previous, next) {
    if (previous === next) return;
    if (
        !surface.value ||
        previous !== current ||
        props.invalidSource ||
        props.readonly ||
        !parsedSource(previous).valid ||
        !parsedSource(next).valid
    ) {
        resetHistory();
        return;
    }
    const offsets = captureOffsets();
    pushHistory(undoStack, current, offsets);
    redoStack = [];
    current = next;
    load(next);
    if (offsets) {
        // Preserve the actual selection only in unchanged prefix/suffix text.
        // Never guess a caret inside a structurally replaced fragment.
        const map = offset => {
            if (previous.slice(0, offset) === next.slice(0, offset)) return offset;
            const distance = previous.length - offset;
            return previous.slice(offset) === next.slice(next.length - distance)
                ? next.length - distance
                : null;
        };
        const start = map(offsets.start),
            end = map(offsets.end);
        if (start !== null && end !== null && start >= 0 && end >= start && end <= next.length)
            retainedSelection = { start, end };
    }
    updateHistory();
}
watch(
    () => props.modelValue,
    value => {
        if (value === current || !surface.value) return;
        // A server snapshot, restore, or other unclassified update is a new
        // history boundary, not a local editing command.
        current = value;
        resetHistory();
        load(value);
    }
);
watch(
    () => props.readonly,
    value => {
        if (value) {
            savedRange = null;
            linkOpen.value = false;
        }
    }
);
function selection() {
    const sel = window.getSelection();
    const range = sel?.rangeCount ? sel.getRangeAt(0) : null;
    return range &&
        surface.value?.contains(range.startContainer) &&
        surface.value.contains(range.endContainer)
        ? range
        : null;
}
function captureOffsets() {
    if (sourceMode.value && sourceInput.value)
        return { start: sourceInput.value.selectionStart, end: sourceInput.value.selectionEnd };
    const range = selection() || savedRange;
    if (
        !range ||
        !surface.value.contains(range.startContainer) ||
        !surface.value.contains(range.endContainer)
    )
        return retainedSelection;
    const a = serializeEditor(surface.value, {
        node: range.startContainer,
        offset: range.startOffset
    });
    const b = serializeEditor(surface.value, { node: range.endContainer, offset: range.endOffset });
    const start = translateEditorOffset(a.source, current, a.offset),
        end = translateEditorOffset(b.source, current, b.offset);
    return start === null || end === null ? null : { start, end };
}
function refreshTools() {
    if (!selection()) return;
    const state = {};
    for (const tool of [
        ...inlineTools,
        { command: 'insertOrderedList' },
        { command: 'insertUnorderedList' }
    ]) {
        try {
            state[tool.command] = document.queryCommandState(tool.command);
        } catch {
            state[tool.command] = false;
        }
    }
    active.value = state;
    const format = document.queryCommandValue('formatBlock').toLowerCase().replace(/[<>]/g, '');
    block.value = /^(p|h[2-6]|blockquote|pre)$/.test(format) ? format : 'p';
}
function remember() {
    if (sourceMode.value) return;
    const range = selection();
    if (range) {
        savedRange = range.cloneRange();
        retainedSelection = null;
        refreshTools();
    }
}
function restoreRange() {
    surface.value.focus({ preventScroll: true });
    const sel = window.getSelection();
    if (
        savedRange &&
        surface.value.contains(savedRange.startContainer) &&
        surface.value.contains(savedRange.endContainer)
    ) {
        sel.removeAllRanges();
        sel.addRange(savedRange);
    } else if (retainedSelection) {
        setSelectionRange(retainedSelection.start, retainedSelection.end);
    } else if (!selection()) {
        const range = document.createRange();
        range.selectNodeContents(surface.value);
        range.collapse(false);
        sel.removeAllRanges();
        sel.addRange(range);
    }
}
function protectedRange() {
    const range = selection();
    if (!range) return false;
    return [...surface.value.querySelectorAll('[contenteditable="false"]')].some(node =>
        range.intersectsNode(node)
    );
}
function normalizeNative() {
    if (
        !editorNeedsNormalization(surface.value) &&
        (props.allowImages || !surface.value.querySelector('img'))
    ) {
        decorateEditor(surface.value);
        return;
    }
    // Browser editing can insert div/span/style wrappers. Rebuild only when
    // necessary, ignoring our trusted media src and protected-node attributes.
    const copy = surface.value.cloneNode(true);
    for (const node of copy.querySelectorAll('[contenteditable]'))
        node.removeAttribute('contenteditable');
    for (const img of copy.querySelectorAll('img[src]')) img.removeAttribute('src');
    const result = prepareEditorHtml(copy.innerHTML, {
        paste: true,
        allowImages: props.allowImages
    });
    const inlineOnly = [...result.fragment.childNodes].every(
        node =>
            node.nodeType === Node.TEXT_NODE ||
            /^(a|b|strong|i|em|u|s|sub|sup|code|br)$/.test(node.localName)
    );
    if (inlineOnly && result.fragment.textContent.trim()) {
        const paragraph = document.createElement('p');
        paragraph.append(result.fragment);
        result.fragment.append(paragraph);
        result.changed = true;
    }
    if (result.changed) {
        const range = selection();
        const textOffset = range
            ? (() => {
                  const r = document.createRange();
                  r.selectNodeContents(surface.value);
                  r.setEnd(range.endContainer, range.endOffset);
                  return r.toString().length;
              })()
            : null;
        surface.value.replaceChildren(result.fragment);
        decorateEditor(surface.value);
        if (textOffset !== null) {
            const walker = document.createTreeWalker(surface.value, NodeFilter.SHOW_TEXT);
            let remaining = textOffset,
                node;
            while ((node = walker.nextNode())) {
                if (remaining <= node.length) {
                    const r = document.createRange();
                    r.setStart(node, remaining);
                    r.collapse(true);
                    const sel = window.getSelection();
                    sel.removeAllRanges();
                    sel.addRange(r);
                    break;
                }
                remaining -= node.length;
            }
        }
    } else decorateEditor(surface.value);
}
function onInput() {
    if (locked.value || composing) return;
    normalizeNative();
    // An empty contenteditable may contain a browser placeholder <br>.
    const html = serializeEditor(surface.value).source;
    change(html === '<br>' || html === '<p><br></p>' ? '' : html);
    remember();
}
function command(name, value = null) {
    if (locked.value || sourceMode.value) return;
    restoreRange();
    if (protectedRange()) return;
    beforeEditSelection = captureOffsets();
    document.execCommand(name, false, value);
    onInput();
}
function formatBlock(value) {
    if (/^(p|h[2-6]|blockquote|pre)$/.test(value)) command('formatBlock', value);
}
function paste(event) {
    if (locked.value || protectedRange()) return;
    const html = event.clipboardData?.getData('text/html'),
        plain = event.clipboardData?.getData('text/plain') || '';
    const raw = html || escapeBlockText(plain).replace(/\r?\n/g, '<br>');
    const { fragment } = prepareEditorHtml(raw, { paste: true, allowImages: props.allowImages });
    const box = document.createElement('div');
    box.append(fragment);
    command('insertHTML', serializeEditor(box).source);
}
function history(direction) {
    if (locked.value || sourceMode.value || props.invalidSource) return;
    const from = direction === 'undo' ? undoStack : redoStack,
        to = direction === 'undo' ? redoStack : undoStack;
    if (!from.length) return;
    const snapshot = from.at(-1);
    // Defense in depth: no invalid source/legacy snapshot can enter the DOM
    // through history, even if the caller changes in the future.
    if (!parsedSource(snapshot.value).valid) {
        resetHistory();
        return;
    }
    pushHistory(to, current, captureOffsets());
    from.pop();
    load(snapshot.value);
    change(snapshot.value, false);
    surface.value.focus({ preventScroll: true });
    const offsets = snapshot.offsets || {
        start: snapshot.value.length,
        end: snapshot.value.length
    };
    setSelectionRange(offsets.start, offsets.end);
    updateHistory();
}
const undo = () => history('undo'),
    redo = () => history('redo');
function onKey(event) {
    if (locked.value) return;
    if ((event.ctrlKey || event.metaKey) && !event.altKey) {
        const key = event.key.toLowerCase();
        if (key === 'z' || key === 'y') {
            event.preventDefault();
            (key === 'y' || event.shiftKey ? redo : undo)();
        } else if (['b', 'i', 'u'].includes(key)) {
            event.preventDefault();
            command({ b: 'bold', i: 'italic', u: 'underline' }[key]);
        }
    }
}
function beforeInput(event) {
    if (event.inputType === 'historyUndo' || event.inputType === 'historyRedo') {
        event.preventDefault();
        (event.inputType === 'historyUndo' ? undo : redo)();
    } else if (locked.value || (event.inputType?.startsWith('format') && protectedRange()))
        event.preventDefault();
    else if (!composing) beforeEditSelection = captureOffsets();
}
function onClick(event) {
    if (event.target.closest('a')) event.preventDefault();
}
function openLink() {
    remember();
    if (locked.value || protectedRange()) return;
    linkTarget.value = '';
    linkOpen.value = true;
    nextTick(() => linkInput.value?.focus());
}
function closeLink() {
    linkOpen.value = false;
    restoreRange();
}
function applyLink() {
    if (!validLink.value || locked.value) return;
    const href = linkTarget.value.trim();
    linkOpen.value = false;
    restoreRange();
    if (selection()?.collapsed)
        command(
            'insertHTML',
            '<a href="' + escapeBlockText(href) + '">' + escapeBlockText(href) + '</a>'
        );
    else command('createLink', href);
}
function toggleSource() {
    closeInsert(false);
    closeFormat(false);
    linkOpen.value = false;
    sourceMode.value = !sourceMode.value;
    if (!sourceMode.value) load(current);
    nextTick(() => focus({ preventScroll: true }));
}
function sourceChanged(event) {
    if (props.readonly) return;
    const value = event.target.value;
    const { fragment, changed } = prepareEditorHtml(value, { allowImages: props.allowImages });
    const canonical = serializeEditor(fragment).source;
    const invalid =
        changed || (value !== canonical && translateEditorOffset(value, canonical, 0) === null);
    // Keep every typed source character in the draft (dirty/exit protection);
    // block automatic and manual writes until newly entered source is valid.
    emit('source-invalid', invalid);
    // Source textarea has its native editing history. Do not retain invalid
    // intermediate source as a visual undo snapshot (which could bypass the
    // source validation when undo is invoked after correction).
    resetHistory();
    change(value, false);
    updateHistory();
}
function onBlur() {
    if (sourceMode.value && sourceInput.value) {
        emit('blur', {
            target: {
                selectionStart: sourceInput.value.selectionStart,
                selectionEnd: sourceInput.value.selectionEnd
            }
        });
        return;
    }
    remember();
    const range = savedRange;
    if (!range || locked.value) {
        emit('blur', { target: { selectionStart: null, selectionEnd: null } });
        return;
    }
    const start = serializeEditor(surface.value, {
        node: range.startContainer,
        offset: range.startOffset
    });
    const end = serializeEditor(surface.value, {
        node: range.endContainer,
        offset: range.endOffset
    });
    emit('blur', {
        target: {
            selectionStart: translateEditorOffset(start.source, current, start.offset),
            selectionEnd: translateEditorOffset(end.source, current, end.offset)
        }
    });
}
function focus(options) {
    (sourceMode.value ? sourceInput.value : surface.value)?.focus(options);
}
function setSelectionRange(start, end) {
    if (sourceMode.value) {
        sourceInput.value?.setSelectionRange(start, end);
        return;
    }
    const canonical = serializeEditor(surface.value).source;
    const a = translateEditorOffset(current, canonical, start),
        b = translateEditorOffset(current, canonical, end);
    if (a === null || b === null || a > b) return;
    const left = editorBoundary(surface.value, a),
        right = editorBoundary(surface.value, b);
    const range = document.createRange();
    range.setStart(left.node, left.offset);
    range.setEnd(right.node, right.offset);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    savedRange = range.cloneRange();
}
const compositionStart = () => {
        beforeEditSelection = captureOffsets();
        composing = true;
    },
    compositionEnd = () => {
        composing = false;
        onInput();
    };
const selectionChanged = () => {
    if (selection()) remember();
};
onMounted(() => {
    load(current);
    surface.value.addEventListener('compositionstart', compositionStart);
    surface.value.addEventListener('compositionend', compositionEnd);
    document.addEventListener('selectionchange', selectionChanged);
    document.addEventListener('pointerdown', outsideInsert);
    document.addEventListener('focusin', outsideInsert);
    document.addEventListener('pointerdown', outsideFormat);
    document.addEventListener('focusin', outsideFormat);
    window.addEventListener('resize', positionPopup);
    window.addEventListener('scroll', positionPopup, { passive: true });
    document.execCommand('defaultParagraphSeparator', false, 'p');
    document.execCommand('styleWithCSS', false, false);
});
onBeforeUnmount(() => {
    document.removeEventListener('selectionchange', selectionChanged);
    document.removeEventListener('pointerdown', outsideInsert);
    document.removeEventListener('focusin', outsideInsert);
    document.removeEventListener('pointerdown', outsideFormat);
    document.removeEventListener('focusin', outsideFormat);
    window.removeEventListener('resize', positionPopup);
    window.removeEventListener('scroll', positionPopup);
});
defineExpose({
    focus,
    setSelectionRange,
    captureSelection: onBlur,
    focusInsert,
    applyLocalTransaction,
    resetHistory
});
</script>

<style scoped>
/* Compact Snow-style toolbar and independently scrolling content: adapted
   from vrn-history QuillInput/style.css, workspace.css and comfort-palette.css. */
.visual-article-editor {
    min-width: 0;
    border: 1px solid var(--color-border, #cbd5e1);
    border-radius: 8px;
    overflow: visible;
    background: var(--color-surface, #fff);
}
.visual-toolbar {
    position: relative;
    border-radius: 8px 8px 0 0;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    min-height: 38px;
    gap: 2px;
    padding: 3px 5px;
    background: var(--color-surface-muted, #f6f7f9);
    border-bottom: 1px solid var(--color-border, #cbd5e1);
}
.visual-insert-menu {
    position: absolute;
    z-index: 5;
    right: 5px;
    top: 100%;
    width: min(310px, calc(100% - 10px));
    max-height: 60vh;
    overflow: auto;
    padding: 6px;
    border: 1px solid var(--color-border, #cbd5e1);
    border-radius: 8px;
    background: var(--color-surface, #fff);
    box-shadow: 0 6px 20px #0002;
}
.visual-insert-group {
    padding: 4px 0;
    border-bottom: 1px solid var(--color-border, #cbd5e1);
}
.visual-insert-group:last-child {
    border: 0;
}
.visual-insert-group strong {
    display: block;
    color: var(--color-text-muted, #697481);
    font-size: 11px;
    padding: 3px 8px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}
.visual-insert-group button {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    min-height: 36px;
    border: 0;
    border-radius: 4px;
    background: transparent;
    text-align: left;
    color: inherit;
    font: inherit;
    font-size: 13px;
    padding: 6px 8px;
    cursor: pointer;
    overflow-wrap: anywhere;
}
.visual-insert-group button:hover:not(:disabled),
.visual-insert-group button:focus-visible {
    background: var(--color-surface-muted, #f6f7f9);
    outline: 2px solid #3475a7;
    outline-offset: -2px;
}
.visual-insert-group button:disabled {
    opacity: 0.5;
    cursor: not-allowed;
}
.visual-insert-group button span {
    width: 24px;
    flex-shrink: 0;
    text-align: center;
}
.visual-tools.visual-mobile-format {
    display: none;
}
.visual-format-menu select {
    margin: 4px 8px;
    max-width: calc(100% - 16px);
    min-height: 44px;
    font: inherit;
}
.visual-insert-group button[aria-pressed='true'] {
    background: var(--color-surface-muted, #f6f7f9);
    font-weight: 700;
}
.visual-tools {
    display: inline-flex;
    align-items: center;
    gap: 1px;
    padding: 0 4px;
    border-right: 1px solid var(--color-border, #d1d5db);
}
.visual-tools:last-child {
    border: 0;
}
.visual-tools button,
.visual-tools select {
    font: inherit;
    color: inherit;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    min-width: 32px;
    height: 34px;
    padding: 3px 6px;
    cursor: pointer;
    font-size: 15px;
}
.visual-tools button[aria-pressed='true'],
.visual-tools button:hover:not(:disabled) {
    background: var(--color-surface, #fff);
    border-color: var(--color-border, #b8c2cd);
}
.visual-tools button:disabled,
.visual-tools select:disabled {
    opacity: 0.42;
    cursor: not-allowed;
}
.visual-tools button:focus-visible,
.visual-tools select:focus-visible,
.visual-surface:focus-visible {
    outline: 2px solid #3475a7;
    outline-offset: -2px;
}
.visual-mode {
    margin-left: auto;
}
.visual-surface {
    min-height: 300px;
    max-height: 70vh;
    overflow: auto;
    padding: 15px 18px;
    font: inherit;
    line-height: 1.55;
    overflow-wrap: anywhere;
    white-space: normal;
}
.visual-surface:empty::before {
    content: 'Введите текст статьи…';
    color: var(--color-text-muted, #697481);
    pointer-events: none;
}
.visual-surface :deep(p) {
    margin: 0 0 0.85em;
}
.visual-surface :deep(h2),
.visual-surface :deep(h3),
.visual-surface :deep(h4),
.visual-surface :deep(h5),
.visual-surface :deep(h6) {
    margin: 0.9em 0 0.4em;
    line-height: 1.25;
}
.visual-surface :deep(blockquote) {
    border-left: 3px solid #aeb8c1;
    margin: 0.75em 0;
    padding: 4px 12px;
}
.visual-surface :deep(pre) {
    white-space: pre-wrap;
    background: var(--color-surface-muted, #f4f4f4);
    padding: 10px;
}
.visual-surface :deep(table) {
    border-collapse: collapse;
    max-width: 100%;
    margin: 1em 0;
}
.visual-surface :deep(th),
.visual-surface :deep(td) {
    border: 1px solid var(--color-border, #cbd5e1);
    padding: 5px 8px;
    overflow-wrap: anywhere;
}
.visual-surface :deep(figure) {
    margin: 1em 0;
}
.visual-surface :deep(img) {
    max-width: 100%;
    max-height: 300px;
    object-fit: contain;
    min-width: 44px;
}
.visual-surface :deep([contenteditable='false']) {
    cursor: default;
}
.visual-surface :deep(a) {
    text-decoration: underline;
    color: #21618a;
}
.visual-source {
    box-sizing: border-box;
    display: block;
    width: 100%;
    min-height: 300px;
    border: 0;
    padding: 12px;
    resize: vertical;
    font: 13px/1.5 monospace;
}
.visual-help,
.visual-warning {
    margin: 0;
    padding: 7px 10px;
    font-size: 12px;
    border-top: 1px solid var(--color-border, #cbd5e1);
    color: var(--color-text-muted, #52606d);
}
.visual-warning {
    background: #fff4d8;
    color: #644900;
}
.visual-link-panel {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    padding: 9px;
    border-bottom: 1px solid var(--color-border, #cbd5e1);
}
.visual-link-panel input {
    flex: 1;
    min-width: 140px;
}
@media (max-width: 600px) {
    .visual-desktop-tools {
        display: none;
    }
    .visual-tools.visual-mobile-format {
        display: inline-flex;
    }
    .visual-toolbar {
        flex-wrap: nowrap;
        gap: 0;
        min-height: 48px;
        padding: 2px 3px;
    }
    .visual-tools {
        padding: 0 2px;
    }
    .visual-tools button,
    .visual-tools select {
        min-width: 44px;
        height: 44px;
        white-space: nowrap;
    }
    .visual-insert-menu {
        max-height: min(65vh, 440px);
    }
    .visual-insert-group button {
        min-height: 44px;
    }
    .visual-surface {
        padding: 10px;
        min-height: 260px;
    }
    .visual-mode {
        margin-left: auto;
    }
}
</style>
