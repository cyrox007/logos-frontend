import test from 'node:test';
import assert from 'node:assert/strict';
import {
    metricaCounter,
    metricaPage,
    cleanMetricaRoute,
    safeMetricaReferrer,
    createMetricaTracker,
    readMetricaChoice,
    writeMetricaChoice,
    METRICA_OPTIONS
} from '../src/domain/metrica.mjs';

const origin = 'https://example.test';
const route = (name, path, others = {}) => ({ name, path, fullPath: path, meta: {}, ...others });
const settle = () => new Promise(resolve => setImmediate(resolve));

test('Допускается только необязательный канонический номер счётчика', () => {
    assert.equal(metricaCounter('123456789'), '123456789');
    for (const value of [null, 123, true, '', '0', '01', '1.2', '12345678901', '<script>', ' 123'])
        assert.equal(metricaCounter(value), null);
});

test('Метрика принимает только известные публичные чистые канонические URL', () => {
    const path = '/catalog/samples/publication';
    const current = route('publication', path);
    assert.equal(metricaPage(current, origin + path, origin), origin + path);
    assert.equal(metricaPage(current, origin + '/catalog', origin), null);
    assert.equal(metricaPage(current, origin + path + '?q=secret', origin), null);
    assert.equal(metricaPage(current, 'https://other.test' + path, origin), null);
    assert.equal(
        metricaPage(route('not-found', '/hidden-entry'), origin + '/hidden-entry', origin),
        null
    );
    assert.equal(cleanMetricaRoute(route('home', '/', { meta: { editor: true } })), false);
    assert.equal(
        cleanMetricaRoute(
            route('catalog', '/catalog', { fullPath: '/catalog?q=secret', query: { q: 'secret' } })
        ),
        false
    );
    assert.equal(
        cleanMetricaRoute(route('home', '/', { fullPath: '/#qr=private', hash: '#qr=private' })),
        false
    );
    assert.equal(
        cleanMetricaRoute(route('publication', '/catalog/name/person%40example.test')),
        false
    );
    assert.equal(safeMetricaReferrer(origin + '/hidden-entry', origin), null);
    assert.equal(safeMetricaReferrer('https://search.test/?q=secret', origin), null);
    assert.equal(safeMetricaReferrer('https://search.test/', origin), 'https://search.test/');
});

test('Решение хранится только для текущего счётчика, отказ или недоступное хранилище безопасны', () => {
    let saved;
    const storage = { getItem: () => saved, setItem: (key, value) => (saved = value) };
    assert.equal(readMetricaChoice(storage, '123'), null);
    writeMetricaChoice(storage, '123', 'accept');
    assert.equal(readMetricaChoice(storage, '123'), 'accept');
    assert.equal(readMetricaChoice(storage, '125'), null);
    writeMetricaChoice(storage, '123', 'reject');
    assert.equal(readMetricaChoice(storage, '123'), 'reject');
    assert.equal(
        readMetricaChoice(
            {
                getItem: () => {
                    throw Error();
                }
            },
            '123'
        ),
        null
    );
});

test('Один init, один hit на чистый переход; отказ, отзыв и непубличный URL без hit', async () => {
    let loads = 0;
    const calls = [];
    const tracker = createMetricaTracker({
        load: async () => {
            loads++;
            return true;
        },
        call: (...args) => calls.push(args),
        referrer: ''
    });
    const first = { counter: '123', allowed: false, eligible: true, page: origin + '/' };
    tracker.update(first);
    await settle();
    assert.equal(loads, 0);
    tracker.update({ ...first, allowed: true });
    tracker.update({ ...first, allowed: true });
    await settle();
    assert.equal(loads, 1);
    assert.deepEqual(calls, [
        [123, 'init', METRICA_OPTIONS],
        [123, 'hit', origin + '/', { referer: '', title: '' }]
    ]);
    tracker.update({ ...first, allowed: true, page: null });
    tracker.update({ ...first, allowed: true, page: origin + '/catalog' });
    tracker.update({ ...first, allowed: true, page: origin + '/catalog' });
    assert.equal(calls.filter(row => row[1] === 'hit').length, 2);
    tracker.update({ ...first, allowed: true, eligible: false });
    assert.deepEqual(calls.at(-1), [123, 'destruct']);
    tracker.update({ ...first, allowed: false, page: origin + '/sources' });
    assert.equal(calls.filter(row => row[1] === 'hit').length, 2);
    tracker.dispose();
});

test('Отзыв во время загрузки, ошибка CDN и закрытый referrer не отправляют данные', async () => {
    const input = { counter: '123', allowed: true, eligible: true, page: origin + '/' };
    let resolve;
    const calls = [];
    let loads = 0;
    const tracker = createMetricaTracker({
        load: () => {
            loads++;
            return new Promise(r => (resolve = r));
        },
        call: (...args) => calls.push(args),
        referrer: ''
    });
    tracker.update(input);
    await settle();
    tracker.update({ ...input, allowed: false });
    resolve(true);
    await settle();
    assert.equal(loads, 1);
    assert.deepEqual(calls, []);
    tracker.dispose();
    const unavailable = createMetricaTracker({
        load: async () => false,
        call: (...args) => calls.push(args),
        referrer: ''
    });
    unavailable.update(input);
    await settle();
    assert.deepEqual(calls, []);
    const hidden = createMetricaTracker({
        load: async () => {
            throw Error('Forbidden load');
        },
        call: (...args) => calls.push(args),
        referrer: null
    });
    hidden.update(input);
    await settle();
    assert.deepEqual(calls, []);
});
