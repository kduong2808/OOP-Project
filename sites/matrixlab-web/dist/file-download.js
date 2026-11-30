const dialog = document.createElement('dialog');
dialog.setAttribute('aria-labelledby', 'save-file-title');
dialog.innerHTML = `
  <form method="dialog">
    <h2 id="save-file-title">Lưu tệp</h2>
    <label>Tên tệp <input type="text" required maxlength="180"></label>
    <p role="alert" hidden></p>
    <div class="dialog-actions">
      <button class="button outline" type="button">Hủy</button>
      <button class="button primary" type="submit">Lưu</button>
    </div>
  </form>`;

const form = dialog.querySelector('form');
const nameInput = dialog.querySelector('input');
const errorText = dialog.querySelector('[role="alert"]');
const submit = dialog.querySelector('[type="submit"]');
const cancel = dialog.querySelector('[type="button"]');
let pending;

export function downloadFile(blob, name) {
  const dot = name.lastIndexOf('.');
  pending = {blob, extension: dot < 0 ? '' : name.slice(dot)};
  nameInput.value = name;
  errorText.hidden = true;
  if (!dialog.isConnected) document.body.append(dialog);
  if (!dialog.open) dialog.showModal();
  nameInput.focus();
  nameInput.select();
}

cancel.addEventListener('click', () => dialog.close());
dialog.addEventListener('cancel', event => {
  if (submit.disabled) event.preventDefault();
});
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (!pending || submit.disabled) return;
  const {blob, extension} = pending;
  const input = nameInput.value.trim();
  if (!input || /[<>:"/\\|?*]/.test(input)) {
    errorText.textContent = 'Tên tệp cần ít nhất một ký tự và không được chứa ký tự cấm.';
    errorText.hidden = false;
    return;
  }
  const name = extension && !input.toLowerCase().endsWith(extension.toLowerCase()) ? input + extension : input;
  submit.disabled = cancel.disabled = true;
  errorText.hidden = true;
  try {
    let handle;
    if (typeof window.showSaveFilePicker === 'function' && window.self === window.top) {
      try {
        handle = await window.showSaveFilePicker({suggestedName: name});
      } catch (error) {
        if (error.name !== 'SecurityError' && error.name !== 'NotSupportedError') throw error;
      }
    }
    if (handle) {
      const stream = await handle.createWritable();
      await stream.write(blob);
      await stream.close();
    } else {
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
    }
    dialog.close();
  } catch (error) {
    if (error.name !== 'AbortError') {
      errorText.textContent = error.message;
      errorText.hidden = false;
    }
  } finally {
    submit.disabled = cancel.disabled = false;
  }
});
