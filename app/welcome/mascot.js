const $ = selector => document.querySelector(selector);
export const motion = {active: !matchMedia("(prefers-reduced-motion: reduce)").matches};
function syncMotion(){
  const label = motion.active ? "Tạm dừng chuyển động" : "Bật chuyển động";
  $("#motion").title = label;
  $("#motion").setAttribute("aria-label",label);
  document.body.classList.toggle("paused", !motion.active);
  motion.onchange?.();
}
$("#motion").onclick = () => {motion.active = !motion.active; syncMotion();};
syncMotion();

