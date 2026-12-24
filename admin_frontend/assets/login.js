const form = document.querySelector("[data-login-form]");
const errorMessage = document.querySelector("[data-login-error]");
const submitButton = document.querySelector("[data-login-submit]");

async function jsonRequest(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const stopLoading = window.DNALoader?.begin({ surface: "admin", size: method === "GET" ? "medium" : "compact", label: "Проверка доступа" });
  try {
    const { response, data: result } = await window.DNALoader.requestJSON(url, { credentials: "same-origin", cache: "no-store", ...options });
    const data = result || {};
    if (!response.ok) throw new Error(typeof data.error === "string" ? data.error : "Сервис временно недоступен.");
    return data;
  } finally {
    stopLoading?.();
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (!form.reportValidity()) return;
  errorMessage.textContent = "";
  window.DNALoader?.setButton(submitButton, "Войти");
  try {
    const csrf = await jsonRequest("/api/admin/auth/csrf");
    const username = form.elements.namedItem("username").value.trim();
    const password = form.elements.namedItem("password").value;
    await jsonRequest("/api/admin/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf.csrf_token },
      body: JSON.stringify({ username, password })
    });
    window.location.assign("/admin/");
  } catch (error) {
    errorMessage.textContent = error.message;
  } finally {
    if (window.DNALoader) window.DNALoader.restoreButton(submitButton, "Войти");
    else submitButton.disabled = false;
  }
});
