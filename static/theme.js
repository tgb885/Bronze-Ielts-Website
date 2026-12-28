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
