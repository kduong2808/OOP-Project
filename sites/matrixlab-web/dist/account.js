const TABLE = 'matrixlab_workspaces';
const SNAPSHOT_LIMIT = 2 * 1024 * 1024;
const SDK_URL = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.119.2/+esm';

export function setupAccount({snapshot, restore, confirm, beforeRedirect}) {
  const find = id => document.getElementById(id);
  const button = find('account-button');
  const dialog = find('account-dialog');
  const status = find('account-status');
  const google = find('account-google');
  const actions = find('account-actions');
  const name = find('account-name');
  const save = find('account-save');
  const load = find('account-load');
  const signout = find('account-signout');
  let client, user, metadata;
  let working = false;
  let state = 'loading';

  function render() {
    google.hidden = state !== 'ready' || Boolean(user);
    actions.hidden = !user;
    find('account-title').textContent = user ? 'Tài khoản MatrixLab' : 'Đăng nhập MatrixLab';
    find('account-guest').hidden = Boolean(user);
    name.textContent = user?.email || '';
    google.disabled = working;
    load.disabled = working || !metadata;
    save.disabled = working;
    signout.disabled = working;
    button.classList.toggle('signed-in', Boolean(user));
  }

  function describeBackup() {
    status.textContent = metadata
      ? `Bản lưu gần nhất lúc ${new Date(metadata.updated_at).toLocaleString('vi-VN')}.`
      : 'Tài khoản chưa có bản lưu.';
  }

  async function readMetadata(owner) {
    const {data, error} = await client.from(TABLE).select('revision,updated_at')
      .eq('owner_id', owner).maybeSingle();
    if (error) throw new Error('Không đọc được bản lưu trên tài khoản.');
    return data;
  }

  async function perform(action) {
    if (working) return;
    working = true;
    render();
    try {
      await action();
    } catch (error) {
      status.textContent = error.message || 'Thử lại sau.';
    } finally {
      working = false;
      render();
    }
  }

  async function refreshBackup() {
    const owner = user?.id;
    if (!owner) return;
    const current = await readMetadata(owner);
    if (owner !== user?.id) return;
    metadata = current;
    describeBackup();
  }

  button.addEventListener('click', () => {
    dialog.showModal();
    if (user) void perform(refreshBackup);
  });
  google.addEventListener('click', () => perform(async () => {
    if (!client || user) return;
    beforeRedirect();
    const redirectTo = new URL('.', location.href).href;
    const {error} = await client.auth.signInWithOAuth({
      provider: 'google', options: {redirectTo, queryParams: {prompt: 'select_account'}}
    });
    if (error) throw new Error('Không mở được đăng nhập Google. Thử lại sau.');
  }));
  save.addEventListener('click', () => perform(async () => {
    const owner = user?.id;
    if (!owner) return;
    const current = await readMetadata(owner);
    if (owner !== user?.id) return;
    if (current && !await confirm('Thay bản lưu trên tài khoản bằng kho ma trận và lịch sử hiện tại?')) {
      await refreshBackup();
      return;
    }
    if (user?.id !== owner) return;
    const project = snapshot();
    if (new TextEncoder().encode(JSON.stringify(project)).length > SNAPSHOT_LIMIT) {
      throw new Error('Bản lưu vượt 2 MB. Vào Lịch sử → Sao lưu phiên để tải tệp đầy đủ.');
    }
    const query = client.from(TABLE);
    const update = current
      ? query.update({project, revision: current.revision + 1}).eq('owner_id', owner).eq('revision', current.revision)
      : query.insert({owner_id: owner, project});
    const {data, error} = await update.select('revision,updated_at').maybeSingle();
    if (error?.code === '23505' || (!error && !data)) {
      await refreshBackup();
      throw new Error('Một thiết bị khác vừa cập nhật bản lưu. Kiểm tra bản mới trước khi lưu lại.');
    }
    if (error) throw new Error('Không lưu được lên tài khoản. Dữ liệu vẫn có trên thiết bị này.');
    if (user?.id !== owner) return;
    metadata = data;
    describeBackup();
  }));
  load.addEventListener('click', () => perform(async () => {
    const owner = user?.id;
    if (!owner || !await confirm('Mở bản lưu trên tài khoản và thay phiên làm việc trên trình duyệt này?')) return;
    if (user?.id !== owner) return;
    const {data, error} = await client.from(TABLE).select('project')
      .eq('owner_id', owner).maybeSingle();
    if (error || !data) throw new Error('Không tìm thấy bản lưu trên tài khoản.');
    if (user?.id !== owner) return;
    await restore(data.project, () => user?.id === owner);
    dialog.close();
  }));
  signout.addEventListener('click', () => perform(async () => {
    const {error} = await client.auth.signOut({scope: 'local'});
    if (error) throw new Error('Không đăng xuất được. Thử lại sau.');
  }));

  async function initialize() {
    try {
      const response = await fetch('/api/account-config', {signal: AbortSignal.timeout(8000)});
      const config = response.ok ? await response.json() : {enabled: false};
      if (!config.enabled) {
        status.textContent = 'Đăng nhập Google chưa được bật. Trình duyệt này vẫn tự lưu kho ma trận và lịch sử.';
        return;
      }
      const {createClient} = await import(SDK_URL);
      client = createClient(config.url, config.key, {
        auth: {flowType: 'pkce', storageKey: 'matrixlab-account'}
      });
      state = 'ready';
      client.auth.onAuthStateChange((_, session) => {
        const next = session?.user;
        if (next?.id === user?.id && next) return;
        user = next;
        metadata = undefined;
        status.textContent = user
          ? 'Tải bản lưu đang có…'
          : 'Dùng Google để đăng ký hoặc đăng nhập vào MatrixLab.';
        render();
        // Keep database requests outside the auth callback.
        if (user && dialog.open) setTimeout(() => void perform(refreshBackup), 0);
        else if (user) status.textContent = 'Mở Tài khoản để lưu hoặc nạp bản làm việc.';
      });
    } catch {
      state = 'unavailable';
      status.textContent = 'Chưa kết nối được dịch vụ tài khoản. Trình duyệt này vẫn tự lưu dữ liệu.';
    }
    render();
  }

  render();
  void initialize();
}
