// Optional public analytics. Neither a counter nor a visitor decision is inferred.
export const METRICA_SCRIPT = 'https://mc.yandex.ru/metrika/tag.js';
export const METRICA_CHOICE_KEY = 'logos.analytics-choice.v1';
export const METRICA_OPTIONS = Object.freeze({
    defer: true,
    webvisor: false,
    clickmap: false,
    trackLinks: false,
    trackHash: false,
    accurateTrackBounce: false,
    ecommerce: false,
    childIframe: false,
    sendTitle: false
});

export function metricaCounter(value) {
    return typeof value === 'string' && /^[1-9][0-9]{0,9}$/.test(value) ? value : null;
}

const segment = '[a-z0-9]+(?:-[a-z0-9]+)*';
const PUBLIC_PATHS = {
    home: /^\/$/,
    catalog: /^\/catalog$/,
    'all-materials': /^\/materials$/,
    dictionary: /^\/dictionary$/,
    sources: /^\/sources$/,
    category: new RegExp('^/catalog/' + segment + '$'),
    publication: new RegExp('^/catalog/' + segment + '/' + segment + '$'),
    author: new RegExp('^/authors/' + segment + '$'),
    project: new RegExp('^/projects/' + segment + '$'),
    work: new RegExp('^/works/' + segment + '$'),
    source: new RegExp('^/sources/' + segment + '$'),
    'info-page': new RegExp('^/info/' + segment + '$')
};

export function publicMetricaRoute(route) {
    if (
        route?.meta?.editor ||
        typeof route?.name !== 'string' ||
        typeof route?.path !== 'string' ||
        route.path.length > 560
    )
        return false;
    return (
        Object.prototype.hasOwnProperty.call(PUBLIC_PATHS, route.name) &&
        PUBLIC_PATHS[route.name].test(route.path)
    );
}

export function cleanMetricaRoute(route) {
    return (
        publicMetricaRoute(route) &&
        !route.hash &&
        !Object.keys(route.query || {}).length &&
        route.fullPath === route.path
    );
}

// Only an actual canonical public document may be counted. A typed but missing
// slug, stale canonical, pagination/search/QR/query/hash and error routes are not.
export function metricaPage(route, canonical, origin) {
    if (!cleanMetricaRoute(route) || !canonical) return null;
    try {
        const url = new URL(canonical);
        if (
            url.protocol !== 'https:' ||
            url.origin !== origin ||
            url.username ||
            url.password ||
            url.search ||
            url.hash ||
            url.pathname !== route.path
        )
            return null;
        return url.href;
    } catch {
        return null;
    }
}

export function safeMetricaReferrer(referrer, origin) {
    if (!referrer) return '';
    try {
        const url = new URL(referrer);
        if (
            !['https:', 'http:'].includes(url.protocol) ||
            url.username ||
            url.password ||
            url.search ||
            url.hash
        )
            return null;
        if (url.origin !== origin) return url.pathname === '/' ? url.origin + '/' : null;
        return Object.values(PUBLIC_PATHS).some(pattern => pattern.test(url.pathname))
            ? url.href
            : null;
    } catch {
        return null;
    }
}

const METRICA_STORAGE_PROBE = 'logos.analytics-choice.probe';

function storedChoice(storage, counter) {
    const value = JSON.parse(storage.getItem(METRICA_CHOICE_KEY));
    return value?.counter === counter && ['accept', 'reject'].includes(value.choice)
        ? value.choice
        : null;
}

export function hasMetricaSessionRejection(session, counter) {
    try {
        return !!session && storedChoice(session, counter) === 'reject';
    } catch {
        return false;
    }
}

export function readMetricaChoice(storage, counter, session) {
    if (!counter) return null;
    try {
        // A tab-local refusal survives restored access to the persistent store.
        if (session && storedChoice(session, counter) === 'reject') return 'reject';
        const choice = storedChoice(storage, counter);
        if (choice !== 'accept') return choice;
        // Readable consent is not trustworthy when revocation cannot be stored.
        // Probe a separate key, never overwrite a concurrent decision in another tab.
        storage.removeItem(METRICA_STORAGE_PROBE);
        if (storage.getItem(METRICA_STORAGE_PROBE) !== null) return null;
        storage.setItem(METRICA_STORAGE_PROBE, '1');
        if (storage.getItem(METRICA_STORAGE_PROBE) !== '1') return null;
        storage.removeItem(METRICA_STORAGE_PROBE);
        if (storage.getItem(METRICA_STORAGE_PROBE) !== null) return null;
        return storedChoice(storage, counter) === 'accept' ? 'accept' : null;
    } catch {
        return null;
    }
}

export function writeMetricaChoice(storage, counter, choice, session) {
    if (choice === 'reject') {
        // Remove stale consent even if writes now fail (e.g. quota exceeded).
        try {
            storage.removeItem(METRICA_CHOICE_KEY);
        } catch {
            // Some browsers deny removal but still permit replacement.
        }
        try {
            storage.setItem(METRICA_CHOICE_KEY, JSON.stringify({ counter, choice }));
            if (storedChoice(storage, counter) === 'reject') {
                try {
                    session?.removeItem(METRICA_CHOICE_KEY);
                } catch {
                    // The durable rejection already takes precedence.
                }
                return true;
            }
        } catch {
            // Fall back to the current tab, not to an old persistent acceptance.
        }
        try {
            session?.setItem(METRICA_CHOICE_KEY, JSON.stringify({ counter, choice }));
        } catch {
            // The component retains refusal in memory and explains the limitation.
        }
        return false;
    }
    if (choice !== 'accept') return false;
    try {
        storage.setItem(METRICA_CHOICE_KEY, JSON.stringify({ counter, choice }));
        // Only a new explicit acceptance can clear the tab-local refusal.
        session?.removeItem(METRICA_CHOICE_KEY);
        if (readMetricaChoice(storage, counter, session) === 'accept') return true;
    } catch {
        // A failed acceptance must not enable analytics or leave stale consent.
    }
    writeMetricaChoice(storage, counter, 'reject', session);
    return false;
}

export function loadMetricaScript(window, document) {
    return new Promise(resolve => {
        // Unexpected pre-existing integration: do not create or adopt a second tag.
        if (window.ym || document.querySelector('script[data-logos-metrica]')) {
            resolve(false);
            return;
        }
        // Official loader queue, with no queued init/hit before the load succeeds.
        window.ym = function () {
            (window.ym.a = window.ym.a || []).push(arguments);
        };
        window.ym.l = Date.now();
        const script = document.createElement('script');
        script.dataset.logosMetrica = 'true';
        script.async = true;
        script.referrerPolicy = 'no-referrer';
        script.src = METRICA_SCRIPT;
        script.onload = () => resolve(true);
        script.onerror = () => resolve(false);
        document.head.appendChild(script);
    });
}

// One loader and one active counter. Route changes while the script is pending
// use the latest confirmed page only. Consent withdrawal never dispatches a hit.
export function createMetricaTracker({ load, call, referrer }) {
    let desired = null;
    let active = null;
    let lastPage = null;
    let lastCounter = null;
    let loading = null;
    let ready = false;
    let disposed = false;

    function stop(reset = false) {
        if (active) {
            try {
                call(Number(active), 'destruct');
            } catch {
                // A failed external script must not interfere with page navigation.
            }
            active = null;
        }
        if (reset) {
            lastPage = null;
            lastCounter = null;
        }
    }

    function dispatch() {
        if (disposed || !ready || !desired?.counter || !desired.allowed || !desired.page) return;
        const { counter, page } = desired;
        if (active !== counter) {
            stop(active !== null || lastCounter !== counter);
            try {
                call(Number(counter), 'init', { ...METRICA_OPTIONS });
                active = counter;
            } catch {
                return;
            }
        }
        if (lastPage === page && lastCounter === counter) return;
        try {
            call(Number(counter), 'hit', page, {
                referer: lastCounter === counter && lastPage ? lastPage : referrer,
                title: ''
            });
            lastPage = page;
            lastCounter = counter;
        } catch {
            // No retries or queued backlog; analytics does not block the site.
        }
    }

    return {
        update({ counter, allowed, eligible, page }) {
            if (disposed) return;
            desired = { counter, allowed, page };
            if (!counter || !allowed || !eligible || referrer === null) {
                desired = null;
                stop(!counter || !allowed || (lastCounter !== null && lastCounter !== counter));
                return;
            }
            if (active && active !== counter) stop(true);
            if (!page) return; // new public route waiting on actual canonical metadata
            if (!loading) {
                loading = Promise.resolve()
                    .then(() => {
                        // A decision revoked before this microtask must not start loading.
                        if (disposed || !desired?.counter || !desired.allowed || !desired.page) {
                            loading = null;
                            return false;
                        }
                        return load();
                    })
                    .then(result => {
                        ready = result === true;
                        dispatch();
                    })
                    .catch(() => undefined);
            }
            dispatch();
        },
        dispose() {
            disposed = true;
            desired = null;
            stop(true);
        }
    };
}
