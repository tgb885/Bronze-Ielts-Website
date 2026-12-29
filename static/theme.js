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
// A "Show" button in every password box
document.querySelectorAll("input[type=password]").forEach(input => {
  const box = document.createElement("div"), button = document.createElement("button");
  box.className = "secret";
  input.replaceWith(box);
  button.type = "button";
  const set = visible => {
    input.type = visible ? "text" : "password";
    button.textContent = visible ? "Hide" : "Show";
    button.setAttribute("aria-label", visible ? "Hide the password" : "Show the password");
  };
  button.onclick = () => { set(input.type === "password"); input.focus(); };
  box.append(input, button);
  set(false);
  input.form.addEventListener("submit", () => set(false));      // so the browser still knows that it is a password
});
