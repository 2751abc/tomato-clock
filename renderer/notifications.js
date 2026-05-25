// Notification helpers for the renderer process

const notifications = {
  async show(title, body) {
    if (!document.hasFocus()) {
      await window.electronAPI.showNotification(title, body);
    }
    // Always show in-app toast
    showToast(title, body);
  },
};

function showToast(title, body) {
  const toast = document.getElementById('toast');
  if (!toast) return;

  toast.textContent = `${title}: ${body}`;
  toast.classList.remove('hidden');
  toast.classList.add('show');

  setTimeout(() => {
    toast.classList.remove('show');
    toast.classList.add('hidden');
  }, 4000);
}
