const ANIMALS = [
  { n: "cat", fur: "#FFB067", bg: "#FFF1E0",
    ears: '<path d="M18 22 L24 6 L34 18Z" fill="#FFB067"/><path d="M46 22 L40 6 L30 18Z" fill="#FFB067"/>' +
          '<path d="M22 20 L25 12 L31 19Z" fill="#FFD9B0"/><path d="M42 20 L39 12 L33 19Z" fill="#FFD9B0"/>',
    extra: '<path d="M14 36h10M14 40h10M50 36h-10M50 40h-10" stroke="#E09145" stroke-width="1.6" stroke-linecap="round"/>' },
  { n: "dog", fur: "#C48A5E", bg: "#F6EDE2",
    ears: '<ellipse cx="16" cy="30" rx="8" ry="14" fill="#A6714A"/><ellipse cx="48" cy="30" rx="8" ry="14" fill="#A6714A"/>',
    extra: '<ellipse cx="32" cy="44" rx="11" ry="8" fill="#F0D2B4"/>' },
  { n: "fox", fur: "#FF8C42", bg: "#FFEFE2",
    ears: '<path d="M16 24 L22 6 L34 20Z" fill="#FF8C42"/><path d="M48 24 L42 6 L30 20Z" fill="#FF8C42"/>' +
          '<path d="M21 21 L24 12 L30 20Z" fill="#3B2A22"/><path d="M43 21 L40 12 L34 20Z" fill="#3B2A22"/>',
    extra: '<path d="M32 38 Q20 44 22 52 Q32 58 42 52 Q44 44 32 38Z" fill="#FFFFFF"/>' },
  { n: "panda", fur: "#FFFFFF", bg: "#EEF1F6",
    ears: '<circle cx="18" cy="20" r="9" fill="#2C2960"/><circle cx="46" cy="20" r="9" fill="#2C2960"/>',
    extra: '<ellipse cx="24" cy="33" rx="7" ry="8" fill="#2C2960"/><ellipse cx="40" cy="33" rx="7" ry="8" fill="#2C2960"/>' },
  { n: "bear", fur: "#B98A63", bg: "#F6EEE4",
    ears: '<circle cx="18" cy="20" r="8" fill="#B98A63"/><circle cx="46" cy="20" r="8" fill="#B98A63"/>' +
          '<circle cx="18" cy="20" r="4" fill="#E7C9A9"/><circle cx="46" cy="20" r="4" fill="#E7C9A9"/>',
    extra: '<ellipse cx="32" cy="42" rx="10" ry="7" fill="#E7C9A9"/>' },
  { n: "bunny", fur: "#F5F0FA", bg: "#FBEFF6",
    ears: '<ellipse cx="24" cy="12" rx="6" ry="16" fill="#F5F0FA"/><ellipse cx="40" cy="12" rx="6" ry="16" fill="#F5F0FA"/>' +
          '<ellipse cx="24" cy="13" rx="3" ry="11" fill="#FFC7DA"/><ellipse cx="40" cy="13" rx="3" ry="11" fill="#FFC7DA"/>',
    extra: "" },
  { n: "koala", fur: "#A8B2C4", bg: "#EDF1F7",
    ears: '<circle cx="14" cy="28" r="11" fill="#A8B2C4"/><circle cx="50" cy="28" r="11" fill="#A8B2C4"/>' +
          '<circle cx="14" cy="28" r="6" fill="#D5DCE8"/><circle cx="50" cy="28" r="6" fill="#D5DCE8"/>',
    extra: '<ellipse cx="32" cy="42" rx="7" ry="9" fill="#3B3550"/>' },
  { n: "frog", fur: "#7FD17F", bg: "#EAFBEA", noEyes: true,
    ears: '<circle cx="21" cy="18" r="10" fill="#7FD17F"/><circle cx="43" cy="18" r="10" fill="#7FD17F"/>' +
          '<circle cx="21" cy="18" r="6" fill="#FFFFFF"/><circle cx="43" cy="18" r="6" fill="#FFFFFF"/>' +
          '<circle cx="21" cy="19" r="3" fill="#2C2960"/><circle cx="43" cy="19" r="3" fill="#2C2960"/>',
    extra: '<path d="M22 42 Q32 50 42 42" stroke="#3E8E3E" stroke-width="2.4" fill="none" stroke-linecap="round"/>' },
  { n: "penguin", fur: "#3B4A63", bg: "#E9F1FA", ears: "",
    extra: '<ellipse cx="32" cy="40" rx="15" ry="16" fill="#FFFFFF"/>' +
           '<path d="M28 38 L32 44 L36 38 L32 35Z" fill="#FFB020"/>' },
  { n: "owl", fur: "#9B7BC4", bg: "#F1EBFA",
    ears: '<path d="M17 20 L23 8 L31 18Z" fill="#9B7BC4"/><path d="M47 20 L41 8 L33 18Z" fill="#9B7BC4"/>',
    extra: '<circle cx="24" cy="33" r="9" fill="#DCCCF2"/><circle cx="40" cy="33" r="9" fill="#DCCCF2"/>' +
           '<path d="M29 41 L32 46 L35 41Z" fill="#FFB020"/>' },
  { n: "pig", fur: "#FFA8C0", bg: "#FDEDF3",
    ears: '<path d="M18 24 L24 10 L33 20Z" fill="#FFA8C0"/><path d="M46 24 L40 10 L31 20Z" fill="#FFA8C0"/>',
    extra: '<ellipse cx="32" cy="42" rx="10" ry="7" fill="#FF8FAE"/>' +
           '<circle cx="29" cy="42" r="1.8" fill="#D0567B"/><circle cx="35" cy="42" r="1.8" fill="#D0567B"/>' },
  { n: "tiger", fur: "#FFC048", bg: "#FFF6E2",
    ears: '<circle cx="18" cy="20" r="8" fill="#FFC048"/><circle cx="46" cy="20" r="8" fill="#FFC048"/>' +
          '<circle cx="18" cy="20" r="4" fill="#FFE3A8"/><circle cx="46" cy="20" r="4" fill="#FFE3A8"/>',
    extra: '<path d="M26 20 L28 27M32 18 L32 26M38 20 L36 27" stroke="#3B2A22" stroke-width="2.6" stroke-linecap="round"/>' },
];

function llHash(str) {
  let h = 0;
  for (let i = 0; i < String(str).length; i++) h = (h * 31 + String(str).charCodeAt(i)) | 0;
  return Math.abs(h);
}

function llEsc(s) {
  return String(s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function animalSVG(name, size, idx) {
  size = size || 40;
  const a = ANIMALS[(idx === undefined || idx === null ? llHash(name) : idx) % ANIMALS.length];
  const eyes = a.noEyes ? "" :
    '<circle cx="25" cy="33" r="3.4" fill="#2C2960"/><circle cx="39" cy="33" r="3.4" fill="#2C2960"/>' +
    '<circle cx="26.2" cy="31.8" r="1.2" fill="#fff"/><circle cx="40.2" cy="31.8" r="1.2" fill="#fff"/>';
  return '<svg class="avatar" width="' + size + '" height="' + size + '" viewBox="0 0 64 64" ' +
    'role="img" aria-label="' + llEsc(name) + ', ' + a.n + '">' +
    '<rect width="64" height="64" rx="32" fill="' + a.bg + '"/>' +
    '<g transform="translate(0,4)">' + a.ears +
    '<ellipse cx="32" cy="36" rx="21" ry="19" fill="' + a.fur + '"/>' + a.extra + eyes +
    '<ellipse cx="21" cy="41" rx="4" ry="2.6" fill="#FF9DB0" opacity=".5"/>' +
    '<ellipse cx="43" cy="41" rx="4" ry="2.6" fill="#FF9DB0" opacity=".5"/>' +
    "</g></svg>";
}

function avatarFor(person, size) {
  size = size || 40;
  const p = (typeof person === "string" || person == null) ? { name: person } : person;
  const name = p.name || p.learner_id || "?";
  const d = p.avatar || null;

  if (d && d.kind === "photo" && p.learner_id) {
    const src = "/api/avatar/" + encodeURIComponent(p.learner_id) + "?v=" + (d.v || 0);
    return '<span class="avatar-wrap" style="width:' + size + "px;height:" + size + 'px">' +
             animalSVG(name, size) +
             '<img class="avatar avatar-photo" src="' + src + '" width="' + size +
             '" height="' + size + '" alt="' + llEsc(name) + '" onerror="this.remove()">' +
           "</span>";
  }
  const style = (d && d.kind === "animal" && d.style != null) ? +d.style : undefined;
  return animalSVG(name, size, style);
}

async function saveAvatarStyle(idx) {
  const r = await fetch("/api/profile/avatar", {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ kind: "animal", style: idx }),
  });
  if (!r.ok) throw new Error(((await r.json().catch(() => ({}))).detail) || "could not save that");
  return (await r.json()).avatar;
}

async function saveAvatarPhoto(dataUrl) {
  const r = await fetch("/api/profile/avatar", {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ kind: "photo", data: dataUrl }),
  });
  if (!r.ok) throw new Error(((await r.json().catch(() => ({}))).detail) || "could not save that");
  return (await r.json()).avatar;
}

function downscaleImage(file, box) {
  box = box || 256;
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("could not read that file"));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error("that file is not an image"));
      img.onload = () => {
        const side = Math.min(img.width, img.height);
        const c = document.createElement("canvas");
        c.width = c.height = Math.min(box, side);
        const g = c.getContext("2d");
        g.imageSmoothingQuality = "high";
        g.drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side,
                    0, 0, c.width, c.height);
        resolve(c.toDataURL("image/png"));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}
