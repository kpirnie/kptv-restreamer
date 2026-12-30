'use strict';

const title = document.querySelector('#title');
const content = document.querySelector('#content');
const status = document.querySelector('#status');
const sidebar = document.querySelector('#sidebar');
const nav = document.querySelector('#nav');
const menu = document.querySelector('#menu');

let session = {};
let screen = 0;
let poll = null;
let sourceOperationPending = false;

function element(tag, text = '', className = '') {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = className;
    return node;
}

function message(text = '', error = false) {
    status.textContent = text;
    status.classList.toggle('error', error);
}

async function api(route, method = 'GET', data = {}) {
    const options = {method, credentials: 'same-origin', cache: 'no-store'};
    if (method !== 'GET') {
        options.headers = {'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf || ''};
        options.body = JSON.stringify(data);
    }
    const response = await fetch('api/' + route, options);
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
        if (response.status === 401 && method === 'GET' && session.csrf) {
            session = await api('session');
            start();
        }
        throw new Error(payload.detail || 'Request failed (' + response.status + ')');
    }
    return payload;
}

function button(label, action, className = '') {
    const node = element('button', label, className);
    node.type = 'button';
    node.addEventListener('click', async () => {
        node.disabled = true;
        try {
            await action();
        } catch (error) {
            message(error.message, true);
        } finally {
            node.disabled = false;
        }
    });
    return node;
}

function form(parent, action, label = 'Save changes') {
    const node = element('form', '', 'panel');
    const submit = element('button', label, 'primary');
    submit.type = 'submit';
    node.append(submit);
    node.addEventListener('submit', async event => {
        event.preventDefault();
        submit.disabled = true;
        try {
            message();
            await action(new FormData(node));
        } catch (error) {
            message(error.message, true);
        } finally {
            submit.disabled = false;
        }
    });
    parent.append(node);
    return node;
}

function field(formNode, label, name, value = '', options = {}) {
    const wrapper = element('label', label);
    const input = element(options.multiline ? 'textarea' : 'input');
    input.name = name;
    if (!options.multiline) input.type = options.type || 'text';
    input.value = value ?? '';
    if (options.required) input.required = true;
    if (options.autocomplete) input.autocomplete = options.autocomplete;
    if (options.sensitive) input.dataset.sensitive = '';
    if (options.type === 'checkbox') input.checked = Boolean(value);
    wrapper.append(input);
    formNode.insertBefore(wrapper, formNode.lastElementChild);
    return input;
}

function showSensitive(node, label) {
    const toggle = field(node, label, 'show_sensitive', false, {type: 'checkbox'});
    toggle.addEventListener('change', () => {
        for (const input of node.querySelectorAll('[data-sensitive]')) {
            input.type = toggle.checked ? 'text' : 'password';
        }
    });
    return toggle;
}

function table(parent, headers, rows, empty) {
    const panel = element('div', '', 'panel');
    parent.append(panel);
    if (!rows.length) {
        panel.append(element('p', empty));
        return;
    }
    const node = element('table');
    const head = node.createTHead().insertRow();
    for (const header of headers) {
        const cell = element('th', header);
        cell.scope = 'col';
        head.append(cell);
    }
    const body = node.createTBody();
    for (const row of rows) {
        const tr = body.insertRow();
        for (const value of row) {
            const cell = tr.insertCell();
            if (value instanceof Node) cell.append(value);
            else cell.textContent = String(value ?? '');
        }
    }
    panel.append(node);
}

function accountFields(node, change = false) {
    field(node, 'Username', 'username', session.username, {required: true, autocomplete: 'username'});
    field(node, change ? 'Current password' : 'Password', 'password', '', {
        type: 'password', required: true, autocomplete: session.enrollment ? 'new-password' : 'current-password'
    });
    if (change) field(node, 'New password (optional)', 'new_password', '', {
        type: 'password', autocomplete: 'new-password'
    });
    const code = field(node, 'Authenticator code (if enabled)', 'code', '', {autocomplete: 'one-time-code'});
    code.inputMode = 'numeric';
    code.pattern = '[0-9]{6}';
}

function authentication() {
    const enrollment = session.enrollment;
    title.textContent = enrollment ? 'Set up KPTV Restreamer' : 'Sign in to KPTV Restreamer';
    if (!enrollment) {
        accountFields(form(content, async values => {
            await api('login', 'POST', Object.fromEntries(values));
            session = await api('session');
            start();
        }, 'Sign in'));
        return;
    }
    const invite = form(content, async values => {
        const token = values.get('token');
        const data = await api('enrollment', 'POST', {token});
        content.replaceChildren();
        content.append(element('p', 'To enable two-factor authentication, add this setup key to your authenticator app and enter its six-digit code. Leave the code blank to skip.', 'muted'));
        content.append(element('p', data.secret, 'panel'));
        accountFields(form(content, async details => {
            await api('enrollment', 'POST', {...Object.fromEntries(details), token, skip_totp: !details.get('code')});
            session = await api('session');
            start();
        }, 'Create administrator'));
    }, 'Continue');
    field(invite, 'One-time token from the local setup-token command', 'token', '', {
        required: true, type: 'password', autocomplete: 'off'
    });
}

function select(labelText, options, value, parent, action) {
    const label = element('label', labelText);
    const control = element('select');
    for (const item of options) {
        const option = element('option', item || 'All');
        option.value = item;
        control.append(option);
    }
    control.value = value;
    control.addEventListener('change', action);
    label.append(control);
    parent.append(label);
    return control;
}

async function dashboard(target) {
    const data = await api('dashboard');
    const cards = element('div', '', 'cards');
    const metrics = [
        ['Uptime', data.uptime_seconds + ' s'], ['Sources', data.sources],
        ['Channels', data.channels], ['Active upstream connections', data.active_upstreams],
        ['Active clients', data.clients], ['Process CPU', data.cpu_percent == null ? null : data.cpu_percent + '%'],
        ['Process memory', data.memory_bytes == null ? null : (data.memory_bytes / 1048576).toFixed(1) + ' MiB'],
        ['Downstream bandwidth', data.bytes_per_second == null ? null : (data.bytes_per_second / 1024).toFixed(1) + ' KiB/s']
    ];
    for (const [label, value] of metrics) {
        const card = element('article', '', 'panel');
        card.append(element('span', label, 'muted'), element('strong', value ?? 'Unavailable', 'metric'));
        cards.append(card);
    }
    target.replaceChildren(cards);
}

async function channels(target) {
    let page = 1;
    let sequence = 0;
    const controls = element('div', '', 'row');
    const input = element('input');
    input.type = 'search';
    input.placeholder = 'Search channels';
    input.setAttribute('aria-label', 'Search channels');
    controls.append(input);
    const first = await api('channels');
    const sources = select('Source', ['', ...first.sources], '', controls, reset);
    const categories = select('Category', ['', ...first.categories.filter(Boolean)], '', controls, reset);
    const results = element('div');
    target.append(controls, results);

    async function reset() {
        page = 1;
        await load();
    }

    let delay;
    input.addEventListener('input', () => {
        clearTimeout(delay);
        delay = setTimeout(reset, 250);
    });

    async function load() {
        const current = ++sequence;
        try {
            const query = new URLSearchParams({search: input.value, source: sources.value,
                                               category: categories.value, page});
            const data = await api('channels?' + query);
            if (current !== sequence || !target.isConnected) return;
            results.replaceChildren();
            table(results, ['Channel', 'Source', 'Category'],
                data.channels.map(channel => [channel.name, channel.source, channel.category]), 'No channels found');
            const actions = element('div', '', 'row');
            const previous = button('Previous', async () => { page--; await load(); });
            const next = button('Next', async () => { page++; await load(); });
            previous.disabled = page <= 1;
            next.disabled = page * 50 >= data.total;
            actions.append(previous, element('span', 'Page ' + page + ' · ' + data.total + ' results'), next);
            results.append(actions);
        } catch (error) {
            if (target.isConnected) message(error.message, true);
        }
    }
    await load();
}

async function configuration(target, section) {
    const state = await api('configuration');
    const settings = state.configuration;
    const banner = element('p', '', 'muted');
    target.append(banner);
    function restart(fields) {
        banner.textContent = fields.length ? 'Restart required for ' + fields.join(', ').replaceAll('_', ' ') + '.' : '';
    }
    restart(state.restart_required);

    async function save(changes) {
        const result = await api('configuration', 'PUT', {revision: state.revision, configuration: changes});
        state.revision = result.revision;
        restart(result.restart_required);
        message('Configuration saved');
    }

    if (section === 'Xtream Users') {
        const node = form(target, async values => {
            const auth = {enabled: values.has('enabled'), primary_enabled: values.has('primary_enabled'),
                          username: values.get('username'), password: values.get('password')};
            await save({xtream_auth: auth});
        });
        field(node, 'Require Xtream credentials', 'enabled', settings.xtream_auth.enabled, {type: 'checkbox'});
        field(node, 'Enable primary account', 'primary_enabled', settings.xtream_auth.primary_enabled, {type: 'checkbox'});
        field(node, 'Primary Xtream username', 'username', settings.xtream_auth.username);
        field(node, 'Primary Xtream password', 'password', settings.xtream_auth.password,
            {type: 'password', autocomplete: 'off', sensitive: true});
        showSensitive(node, 'Show Xtream password');

        let users = settings.xtream_auth.additional_users;
        const list = element('div');
        const editor = element('div');
        target.append(button('Add Xtream user', () => editUser()), list, editor);

        function renderUsers() {
            list.replaceChildren();
            table(list, ['Additional account', 'Actions'], Object.keys(users).sort().map(username => {
                const actions = element('div', '', 'row');
                actions.append(button('Edit', () => editUser(username)), button('Delete', async () => {
                    if (!window.confirm('Delete ' + username + '?')) return;
                    const next = {...users};
                    delete next[username];
                    await save({xtream_auth: {additional_users: next}});
                    users = next;
                    editor.replaceChildren();
                    renderUsers();
                }));
                return [username, actions];
            }), 'No additional Xtream accounts');
        }

        function editUser(username) {
            editor.replaceChildren();
            const node = form(editor, async values => {
                const name = values.get('username');
                if (name !== username && Object.hasOwn(users, name)) throw new Error('That Xtream username already exists');
                const updated = Object.fromEntries([
                    ...Object.entries(users).filter(([account]) => account !== username),
                    [name, values.get('password')]
                ]);
                await save({xtream_auth: {additional_users: updated}});
                users = updated;
                editor.replaceChildren();
                renderUsers();
            });
            const name = field(node, 'Xtream username', 'username', username, {required: true});
            field(node, 'Xtream password', 'password', username === undefined ? '' : users[username],
                {required: true, type: 'password', autocomplete: 'off', sensitive: true});
            showSensitive(node, 'Show Xtream password');
            name.focus();
        }

        renderUsers();
        return;
    }
    if (section === 'Settings') {
        const {host, port, overrides} = state.effective_bind;
        target.append(element('p', 'Current listener · ' + host + ' · port ' + port, 'muted'));
        if (overrides.length) {
            target.append(element('p', 'Command-line overrides apply to ' + overrides.join(', ').replaceAll('_', ' ') + '.', 'muted'));
        }
        const node = form(target, async values => {
            const changes = {
                bind_host: values.get('bind_host'),
                bind_port: Number(values.get('bind_port')),
                max_total_connections: Number(values.get('max_total_connections')),
                public_url: values.get('public_url'),
                user_agent: values.get('user_agent'),
                log_level: values.get('log_level'),
                filters: {}
            };
            for (const [key, patterns] of Object.entries(settings.filters)) {
                const value = values.get(key);
                changes.filters[key] = value === patterns.join('\n') ? patterns : value.split('\n').filter(Boolean);
            }
            await save(changes);
            settings.filters = changes.filters;
        });
        for (const [key, label, type] of [
            ['bind_host', 'Bind host', 'text'], ['bind_port', 'Bind port', 'number'],
            ['public_url', 'Public URL', 'url'], ['user_agent', 'Upstream user agent', 'text'],
            ['max_total_connections', 'Maximum simultaneous clients and upstream connections', 'number'],
            ['log_level', 'Log level', 'text']
        ]) field(node, label, key, settings[key], {type, required: true});
        for (const [key, patterns] of Object.entries(settings.filters)) {
            field(node, key.replaceAll('_', ' '), key, patterns.join('\n'), {multiline: true});
        }
        return;
    }

    const editor = element('div');
    const list = element('div');
    target.append(button('Add source', () => edit()), list, editor);
    function render() {
        list.replaceChildren();
        table(list, ['Source', 'Type', 'Enabled', 'Actions'], settings.sources.map(source => {
            const controls = element('div');
            const actions = element('div', '', 'row');
            const result = element('p');
            result.setAttribute('role', 'status');
            const test = button('Test', () => operate(source, 'test', result));
            const refresh = button('Refresh', () => operate(source, 'refresh', result));
            for (const control of [test, refresh]) {
                control.dataset.sourceOperation = '';
                control.disabled = sourceOperationPending;
            }
            actions.append(button('Edit', () => edit(source)), test, refresh, button('Delete', async () => {
                    if (!window.confirm('Delete ' + source.name + '?')) return;
                    const next = settings.sources.filter(item => item !== source);
                    await save({sources: next});
                    settings.sources = next;
                    editor.replaceChildren();
                    render();
                }));
            controls.append(actions, result);
            return [source.name, source.type, source.enabled ? 'Yes' : 'No', controls];
        }), 'No sources configured');
    }
    async function operate(source, action, result) {
        if (sourceOperationPending) return;
        sourceOperationPending = true;
        for (const control of document.querySelectorAll('[data-source-operation]')) control.disabled = true;
        result.classList.remove('error');
        result.textContent = action === 'test' ? 'Testing connection…' : 'Refreshing source…';
        try {
            const data = await api('sources/' + action + '?' + new URLSearchParams({name: source.name}), 'POST');
            result.textContent = data.message;
        } catch (error) {
            result.classList.add('error');
            result.textContent = error.message;
        } finally {
            sourceOperationPending = false;
            for (const control of document.querySelectorAll('[data-source-operation]')) control.disabled = false;
        }
    }

    function edit(source) {
        editor.replaceChildren();
        const node = form(editor, async values => {
            const edited = {
                name: values.get('name'), type: values.get('type'), enabled: values.has('enabled'),
                urls: values.getAll('urls').map(url => url.trim()).filter(Boolean),
                max_connections: Number(values.get('max_connections')),
                refresh_interval: Number(values.get('refresh_interval')), order: Number(values.get('order')),
                stream_name_prefix: values.get('stream_name_prefix'), stream_name_suffix: values.get('stream_name_suffix')
            };
            for (const key of ['username', 'password', 'epg_url']) {
                const value = values.get(key);
                edited[key] = value || (source?.[key] === '' ? '' : null);
            }
            const next = source ? settings.sources.map(item => item === source ? edited : item) : [...settings.sources, edited];
            await save({sources: next.map(item => item === edited && source && edited.name !== source.name
                ? {...edited, original_name: source.name} : item)});
            settings.sources = (await api('configuration')).configuration.sources;
            editor.replaceChildren();
            render();
        });
        const name = field(node, 'Source name', 'name', source?.name, {required: true});
        const type = element('label', 'Source type');
        const typeControl = element('select');
        typeControl.name = 'type';
        for (const name of ['m3u', 'xtream']) typeControl.append(element('option', name));
        typeControl.value = source?.type || 'm3u';
        type.append(typeControl);
        node.insertBefore(type, node.lastElementChild);
        const urls = element('fieldset');
        urls.append(element('legend', 'Upstream URLs in fallback order'));
        const addUrl = button('Add URL', () => urlField().focus());
        urls.append(addUrl);
        node.insertBefore(urls, node.lastElementChild);
        const show = showSensitive(node, 'Show source credentials and URLs');
        function urlField(value = '') {
            return field(urls, 'Upstream URL', 'urls', value,
                {type: show.checked ? 'text' : 'password', autocomplete: 'off', sensitive: true});
        }
        for (const url of source?.urls ?? ['']) urlField(url);
        for (const [key, label] of [['username', 'Upstream username'], ['password', 'Upstream password'], ['epg_url', 'EPG URL']]) {
            field(node, label, key, source?.[key], {type: 'password', autocomplete: 'off', sensitive: true});
        }
        field(node, 'Enabled', 'enabled', source?.enabled ?? true, {type: 'checkbox'});
        field(node, 'Connection limit', 'max_connections', source?.max_connections ?? 5, {type: 'number', required: true});
        field(node, 'Refresh interval (seconds)', 'refresh_interval', source?.refresh_interval ?? 300, {type: 'number', required: true});
        field(node, 'Order', 'order', source?.order ?? settings.sources.length, {type: 'number', required: true});
        field(node, 'Stream name prefix', 'stream_name_prefix', source?.stream_name_prefix);
        field(node, 'Stream name suffix', 'stream_name_suffix', source?.stream_name_suffix);
        name.focus();
    }
    render();
}

async function clients(target) {
    const data = await api('clients');
    target.replaceChildren();
    table(target, ['IP address', 'Stream', 'Duration', 'Action'], data.clients.map(client => [
        client.ip, client.stream, client.seconds + ' s',
        button('Disconnect', async () => {
            if (!window.confirm('Disconnect this client?')) return;
            await api('clients/' + encodeURIComponent(client.id), 'DELETE');
            await clients(target);
            message('Client disconnected');
        })
    ]), 'No clients connected');
}

async function logs(target) {
    let rows = target.querySelector('[data-log-rows]');
    if (!rows) {
        const controls = element('div', '', 'row');
        rows = element('div');
        rows.dataset.logRows = '';
        target.append(controls, rows);
        select('Level', ['', 'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'], '', controls, () => {
            logs(target).catch(error => message(error.message, true));
        });
    }
    const level = target.querySelector('select').value;
    const data = await api('logs?' + new URLSearchParams({level}));
    if (level !== target.querySelector('select').value) return;
    rows.replaceChildren();
    table(rows, ['Time', 'Level', 'Component', 'Message'], data.events.map(event => [
        new Date(event.time * 1000).toLocaleString(), event.level, event.component, event.message
    ]), 'No operational events recorded');
}

const screens = {
    Dashboard: dashboard,
    Sources: configuration,
    'Xtream Users': configuration,
    Clients: clients,
    Channels: channels,
    Logs: logs,
    Settings: configuration,
    Account: target => accountFields(form(target, async values => {
        const result = await api('account', 'POST', Object.fromEntries(values));
        session.csrf = result.csrf;
        session.username = values.get('username').trim();
        await go('Account');
        message('Account updated');
    }), true)
};

async function go(name) {
    const generation = ++screen;
    clearTimeout(poll);
    title.textContent = name;
    message();
    for (const item of nav.querySelectorAll('button')) {
        if (item.textContent === name) item.setAttribute('aria-current', 'page');
        else item.removeAttribute('aria-current');
    }
    menu.setAttribute('aria-expanded', 'false');
    nav.classList.remove('open');
    const target = element('div');
    content.replaceChildren(target);
    const polling = [dashboard, clients, logs].includes(screens[name]);
    async function load() {
        if (generation !== screen) return;
        try {
            const clientActionFocused = name === 'Clients' && target.contains(document.activeElement);
            if (!polling || ((!document.hidden || !target.hasChildNodes()) && !clientActionFocused)) {
                await screens[name](target, name);
            }
        } catch (error) {
            if (generation === screen) message(error.message, true);
        }
        if (polling && generation === screen) poll = setTimeout(load, 5000);
    }
    await load();
}

function start() {
    screen++;
    clearTimeout(poll);
    message();
    sidebar.hidden = !session.csrf;
    nav.replaceChildren();
    content.replaceChildren();
    if (!session.csrf) {
        authentication();
        return;
    }
    for (const name of Object.keys(screens)) nav.append(button(name, () => go(name)));
    nav.append(button('Sign out', async () => {
        await api('logout', 'POST');
        session = await api('session');
        start();
    }));
    go('Dashboard');
}

menu.addEventListener('click', () => {
    menu.setAttribute('aria-expanded', String(nav.classList.toggle('open')));
});
api('session').then(data => { session = data; start(); })
    .catch(error => message(error.message, true));
