// The White / Light black button.
{
  const button = document.getElementById("theme"), root = document.documentElement;
  const label = () => { button.textContent = root.dataset.page === "black" ? "White page" : "Light black page"; };
  button.addEventListener("click", () => {
    root.dataset.page = root.dataset.page === "black" ? "white" : "black";
    try { localStorage.page = root.dataset.page; } catch (e) {}
    label();
  });
  label();
}
// An eye in every password box. Press it to see the password, and press it again to hide it.
const EYE = open => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>${open ? '<path d="M4 20 20 4"/>' : ""}</svg>`;
document.querySelectorAll("input[type=password]").forEach(input => {
  const box = document.createElement("div"), button = document.createElement("button");
  box.className = "secret";
  input.replaceWith(box);
  button.type = "button";
  const set = visible => {
    input.type = visible ? "text" : "password";
    button.innerHTML = EYE(visible);
    button.title = visible ? "Hide the password" : "Show the password";
    button.setAttribute("aria-label", button.title);
  };
  button.onclick = () => { set(input.type === "password"); input.focus(); };
  box.append(input, button);
  set(false);
  input.form.addEventListener("submit", () => set(false));      // so the browser still knows that it is a password
});
