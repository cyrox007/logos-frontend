<template>
    <details class="private-files" @toggle="opened">
        <summary>Приватные вложения</summary>
        <p>Только для этой записи. PNG, JPEG, WebP или PDF до 4 МиБ. Не публикуются.</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <ul>
            <li v-for="item in items" :key="item.id">
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="download(item)"
                >
                    Скачать {{ item.name }}
                </button>
                · {{ Math.ceil(item.size_bytes / 1024) }} КиБ
            </li>
        </ul>
        <button
            type="button"
            class="button button--outline"
            :disabled="busy || !!pending"
            @click="load"
        >
            Обновить вложения
        </button>
        <label v-if="editable">
            Выбрать приватный файл
            <input
                ref="picker"
                type="file"
                accept="image/png,image/jpeg,image/webp,application/pdf"
                :disabled="busy || !!pending"
                @change="choose"
            />
        </label>
        <button
            v-if="pending"
            type="button"
            class="button button--primary"
            :disabled="busy || !editable"
            @click="upload"
        >
            Сохранить вложение
        </button>
    </details>
</template>
<script setup>
import { ref, watch, onBeforeUnmount, computed } from 'vue';
const props = defineProps({
    actor: { type: String, required: true },
    kind: { type: String, required: true },
    uid: { type: String, required: true },
    editable: Boolean
});
const emit = defineEmits(['dirty', 'working', 'session-expired']);
const base = '/api/editor/research-media/' + props.kind + '/' + props.uid,
    items = ref([]),
    busy = ref(false),
    pending = ref(null),
    error = ref(''),
    notice = ref(''),
    picker = ref(null);
const dirty = computed(() => !!pending.value);
watch(dirty, v => emit('dirty', v), { flush: 'sync' });
watch(busy, v => emit('working', v), { flush: 'sync' });
let alive = true,
    loaded = false,
    generation = 0;
const controller = new AbortController();
const valid = item =>
    item &&
    /^[0-9a-f-]{36}$/.test(item.id) &&
    typeof item.name === 'string' &&
    ['image/png', 'image/jpeg', 'image/webp', 'application/pdf'].includes(item.mime_type) &&
    Number.isInteger(item.size_bytes) &&
    item.size_bytes > 0 &&
    item.size_bytes <= 4194304 &&
    /^[0-9a-f]{64}$/.test(item.sha256);
function invalidate() {
    generation++;
    items.value = [];
    pending.value = null;
    loaded = false;
    if (picker.value) picker.value.value = '';
    emit('session-expired');
}
watch(() => [props.actor, props.kind, props.uid], invalidate, { flush: 'sync' });
async function verifyActor(expected, expectedGeneration) {
    if (!alive || generation !== expectedGeneration || props.actor !== expected) throw Error();
    const me = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const user = await me.json().catch(() => null);
    if (!alive || generation !== expectedGeneration || props.actor !== expected) throw Error();
    if (me.status === 401 || (me.ok && user?.uid !== expected)) {
        invalidate();
        throw Error();
    }
    if (!me.ok || !user?.permissions?.includes('read')) throw Error();
}
async function request(path = '', options = {}) {
    const expected = props.actor,
        stamp = generation;
    const response = await fetch(base + path, {
        ...options,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal,
        headers: { 'X-Logos-Research-Actor': props.actor, ...options.headers }
    });
    if (!alive) throw Error();
    if (!response.ok) {
        const data = await response.json().catch(() => null);
        if (response.status === 401 || data?.code === 'research_actor_mismatch') {
            invalidate();
        }
        throw Error();
    }
    await verifyActor(expected, stamp);
    return response;
}
async function work(fn) {
    if (busy.value || !alive) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch {
        if (alive)
            error.value =
                'Нет подтверждения операции. Проверьте доступ и повторите без смены файла.';
    } finally {
        if (alive) busy.value = false;
    }
}
async function readList() {
    const expected = props.actor,
        stamp = generation;
    const data = await (await request()).json();
    await verifyActor(expected, stamp);
    if (!Array.isArray(data?.items) || !data.items.every(valid)) throw Error();
    items.value = data.items;
    loaded = true;
}
function load() {
    return work(readList);
}
function opened(event) {
    if (event.target.open && !loaded) void load();
}
function choose(event) {
    const file = event.target.files?.[0];
    if (!file || !props.editable || busy.value || pending.value) return;
    if (
        !['image/png', 'image/jpeg', 'image/webp', 'application/pdf'].includes(file.type) ||
        file.size < 1 ||
        file.size > 4194304
    ) {
        error.value = 'Допустимы PNG, JPEG, WebP или PDF до 4 МиБ.';
        event.target.value = '';
        return;
    }
    pending.value = { id: crypto.randomUUID(), file };
}
function upload() {
    return work(async () => {
        const attempt = pending.value;
        if (!attempt || !props.editable) return;
        const expected = props.actor,
            stamp = generation;
        const data = await (
            await request('/' + attempt.id, {
                method: 'PUT',
                body: attempt.file,
                headers: {
                    'Content-Type': attempt.file.type,
                    'X-Logos-Filename': encodeURIComponent(attempt.file.name)
                }
            })
        ).json();
        await verifyActor(expected, stamp);
        if (
            !valid(data) ||
            data.id !== attempt.id ||
            data.mime_type !== attempt.file.type ||
            data.name !== attempt.file.name.normalize('NFC').trim()
        )
            throw Error();
        await readList();
        if (!items.value.some(i => i.id === data.id && i.sha256 === data.sha256)) throw Error();
        pending.value = null;
        if (picker.value) picker.value.value = '';
        notice.value = 'Приватное вложение сохранено.';
    });
}
function download(item) {
    return work(async () => {
        const expected = props.actor,
            stamp = generation;
        const response = await request('/' + item.id);
        const bytes = await response.arrayBuffer();
        if (bytes.byteLength !== item.size_bytes) throw Error();
        const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
            .map(v => v.toString(16).padStart(2, '0'))
            .join('');
        if (hash !== item.sha256 || !alive) throw Error();
        await verifyActor(expected, stamp);
        const url = URL.createObjectURL(new Blob([bytes], { type: 'application/octet-stream' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = item.name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
}
onBeforeUnmount(() => {
    alive = false;
    controller.abort();
    emit('dirty', false);
    emit('working', false);
});
</script>
<style scoped>
.private-files {
    margin-block: 12px;
    padding: 12px;
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 5px;
    min-width: 0;
    overflow-wrap: anywhere;
}
.private-files label {
    display: grid;
    gap: 6px;
    margin-block: 8px;
}
.private-files input {
    max-width: 100%;
}
</style>
