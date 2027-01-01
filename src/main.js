import '@/styles/tokens.css';
import '@/styles/base.css';
import '@/styles/states.css';
import '@/styles/knowledge-loader.css';
import '@/styles/home.css';
import '@/styles/catalog.css';
import '@/styles/category.css';
import '@/styles/article.css';
import '@/styles/public-prerender.css';

import { createApp } from 'vue';
import App from './App.vue';
import router from '@/router/index';

const target = document.getElementById('app');

// Keep server-rendered public content until the first route is resolved. An
// empty shell (including the hosted editor) receives a neutral loading state,
// never the public chrome associated with Vue Router's START_LOCATION.
function startupNotice(message, role) {
    const notice = document.createElement('div');
    notice.className = 'route-bootstrap';
    const text = document.createElement('p');
    text.setAttribute('role', role);
    text.textContent = message;
    notice.append(text);
    return notice;
}

const waiting = startupNotice('Загрузка страницы…', 'status');
if (!target.firstElementChild) target.append(waiting);

const app = createApp(App).use(router);
router
    .isReady()
    .then(() => app.mount(target))
    .catch(() => {
        const notice = startupNotice('Не удалось загрузить страницу.', 'alert');
        const retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'button button--outline';
        retry.textContent = 'Повторить';
        retry.addEventListener('click', () => window.location.reload());
        notice.append(retry);
        if (waiting.isConnected) waiting.replaceWith(notice);
        else {
            // A public HTML pre-render remains readable even if a chunk fails.
            notice.classList.add('route-bootstrap--inline');
            target.append(notice);
        }
    });
