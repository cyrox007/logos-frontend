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

export function readMetricaChoice(storage, counter) {
    if (!counter) return null;
    try {
        const value = JSON.parse(storage.getItem(METRICA_CHOICE_KEY));
        return value?.counter === counter && ['accept', 'reject'].includes(value.choice)
            ? value.choice
            : null;
    } catch {
        return null;
    }
}
export function writeMetricaChoice(storage, counter, choice) {
    try {
        storage.setItem(METRICA_CHOICE_KEY, JSON.stringify({ counter, choice }));
    } catch {
        // Private browsing may disable storage: retain only the current tab choice.
    }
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
