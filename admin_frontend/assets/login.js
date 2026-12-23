const form = document.querySelector("[data-login-form]");
const errorMessage = document.querySelector("[data-login-error]");
const submitButton = document.querySelector("[data-login-submit]");

async function jsonRequest(url, options = {}) {
  let response;
  try {
    response = await fetch(url, { credentials: "same-origin", cache: "no-store", ...options });
  } catch (_error) {
    throw new Error("Не удалось подключиться к административной панели.");
  }
  let data = {};
  try { data = await response.json(); } catch (_error) { /* Report a generic service error below. */ }
  if (!response.ok) throw new Error(typeof data.error === "string" ? data.error : "Сервис временно недоступен.");
  return data;
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (!form.reportValidity()) return;
  errorMessage.textContent = "";
  submitButton.disabled = true;
  submitButton.textContent = "Проверяем…";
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
    submitButton.disabled = false;
    submitButton.textContent = "Войти";
  }
});
