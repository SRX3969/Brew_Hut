/* Brew Hut — Interactive Storefront, Cart, Carousel & Accessible Forms */

(() => {
  "use strict";

  document.documentElement.classList.add("js-ready");

  const CART_KEY = "brew_hut_cart_v1";
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  const state = {
    menuById: new Map(),
    cart: loadCart(),
    carouselIndex: 1,
    carouselPaused: reducedMotion.matches,
    carouselTimer: null,
  };

  function loadCart() {
    try {
      const raw = sessionStorage.getItem(CART_KEY);
      if (!raw) return {};
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : {};
    } catch {
      return {};
    }
  }

  function saveCart() {
    try {
      sessionStorage.setItem(CART_KEY, JSON.stringify(state.cart));
    } catch {
      // Ignore storage quota errors cleanly
    }
  }

  // --- Bootstrap menu data from API (keeps prices/availability authoritative) ---
  async function loadMenuFromApi() {
    try {
      const res = await fetch("/api/menu", { headers: { Accept: "application/json" } });
      if (!res.ok) return;
      const data = await res.json();
      const grouped = data.menu || {};
      Object.values(grouped).flat().forEach((item) => {
        state.menuById.set(Number(item.id), item);
      });
    } catch {
      // Fall back to DOM attributes rendered by Flask if offline
      document.querySelectorAll(".menu-card").forEach((card) => {
        const id = Number(card.dataset.itemId);
        const name = card.querySelector(".menu-card__title")?.textContent?.trim() || "Item";
        const priceText = card.querySelector(".menu-card__price")?.textContent?.replace(/[^\d]/g, "") || "0";
        state.menuById.set(id, { id, name, price_inr: Number(priceText), available: true });
      });
    }
    // Prune any stale cart items no longer available
    Object.keys(state.cart).forEach((key) => {
      const item = state.menuById.get(Number(key));
      if (!item || !item.available) delete state.cart[key];
    });
    saveCart();
    syncCartUI();
  }

  // --- Menu Category Filtering ---
  const filterChips = document.querySelectorAll(".filter-chip");
  const menuCards = document.querySelectorAll(".menu-card");
  const filterStatus = document.getElementById("menu-filter-status");

  filterChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const selected = chip.dataset.category;
      filterChips.forEach((c) => {
        const active = c === chip;
        c.classList.toggle("is-active", active);
        c.setAttribute("aria-pressed", active ? "true" : "false");
      });

      let visibleCount = 0;
      menuCards.forEach((card) => {
        const show = selected === "All" || card.dataset.category === selected;
        card.hidden = !show;
        if (show) {
          card.classList.add("is-visible");
          visibleCount += 1;
        }
      });

      if (filterStatus) {
        filterStatus.textContent = `Showing ${visibleCount} ${selected === "All" ? "menu" : selected} items.`;
      }
    });
  });

  // --- Cart Operations & Safe DOM Rendering ---
  const toastEl = document.getElementById("cart-toast");
  const toastTextEl = document.getElementById("cart-toast-text");
  const toastOpenBtn = document.getElementById("cart-toast-open");
  let toastTimer = null;

  function showCartToast(itemName) {
    if (!toastEl || !toastTextEl) return;
    toastTextEl.textContent = `Added ${itemName} to your bag`;
    toastEl.hidden = false;
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      toastEl.hidden = true;
    }, 3200);
  }

  toastOpenBtn?.addEventListener("click", () => {
    if (toastEl) toastEl.hidden = true;
    cartDialog?.showModal();
  });

  function updateCartItem(itemId, delta) {
    const id = Number(itemId);
    const item = state.menuById.get(id);
    if (!item || !item.available) return;

    const current = Number(state.cart[id] || 0);
    const next = Math.min(20, current + delta);
    if (next <= 0) {
      delete state.cart[id];
    } else {
      state.cart[id] = next;
    }
    saveCart();
    syncCartUI();
    if (delta > 0) showCartToast(item.name);
  }

  function syncCartUI() {
    let totalCount = 0;
    let totalInr = 0;
    const entries = Object.entries(state.cart)
      .map(([id, qty]) => ({ item: state.menuById.get(Number(id)), qty: Number(qty) }))
      .filter((entry) => entry.item && entry.qty > 0);

    entries.forEach(({ item, qty }) => {
      totalCount += qty;
      totalInr += item.price_inr * qty;
    });

    const badge = document.getElementById("cart-count");
    const openCartBtn = document.getElementById("open-cart-btn");
    if (badge) badge.textContent = String(totalCount);
    if (openCartBtn) {
      openCartBtn.setAttribute(
        "aria-label",
        `Open order bag, ${totalCount} ${totalCount === 1 ? "item" : "items"}`
      );
    }

    // Update menu card action buttons / steppers
    document.querySelectorAll("[data-control-for]").forEach((slot) => {
      const id = Number(slot.dataset.controlFor);
      const item = state.menuById.get(id);
      if (item && !item.available) return;

      const qty = Number(state.cart[id] || 0);
      slot.replaceChildren();
      if (qty > 0) {
        const stepper = document.createElement("div");
        stepper.className = "qty-stepper";

        const minusBtn = document.createElement("button");
        minusBtn.type = "button";
        minusBtn.textContent = "−";
        minusBtn.setAttribute("aria-label", `Decrease quantity of ${item?.name || "item"}`);
        minusBtn.addEventListener("click", () => updateCartItem(id, -1));

        const qtySpan = document.createElement("span");
        qtySpan.textContent = String(qty);

        const plusBtn = document.createElement("button");
        plusBtn.type = "button";
        plusBtn.textContent = "+";
        plusBtn.setAttribute("aria-label", `Increase quantity of ${item?.name || "item"}`);
        plusBtn.addEventListener("click", () => updateCartItem(id, 1));

        stepper.append(minusBtn, qtySpan, plusBtn);
        slot.append(stepper);
      } else {
        const addBtn = document.createElement("button");
        addBtn.type = "button";
        addBtn.className = "btn-add-item";
        addBtn.textContent = "Add to Order";
        addBtn.addEventListener("click", () => updateCartItem(id, 1));
        slot.append(addBtn);
      }
    });

    // Update Cart Drawer List & Totals
    const listEl = document.getElementById("cart-items-list");
    const emptyEl = document.getElementById("cart-empty-state");
    const checkoutForm = document.getElementById("checkout-form");
    const totalDisplay = document.getElementById("cart-total-display");

    if (!listEl || !emptyEl || !checkoutForm || !totalDisplay) return;

    listEl.replaceChildren();
    if (entries.length === 0) {
      emptyEl.hidden = false;
      checkoutForm.hidden = true;
      totalDisplay.textContent = "₹0";
      return;
    }

    emptyEl.hidden = true;
    checkoutForm.hidden = false;
    totalDisplay.textContent = `₹${totalInr}`;

    entries.forEach(({ item, qty }) => {
      const li = document.createElement("li");
      li.className = "cart-item-row";

      const info = document.createElement("div");
      const title = document.createElement("div");
      title.className = "cart-item-row__title";
      title.textContent = item.name;
      const meta = document.createElement("div");
      meta.className = "cart-item-row__meta";
      meta.textContent = `₹${item.price_inr} × ${qty} = ₹${item.price_inr * qty}`;
      info.append(title, meta);

      const controls = document.createElement("div");
      controls.className = "cart-item-controls";

      const dec = document.createElement("button");
      dec.type = "button";
      dec.textContent = "−";
      dec.setAttribute("aria-label", `Remove one ${item.name}`);
      dec.addEventListener("click", () => updateCartItem(item.id, -1));

      const count = document.createElement("span");
      count.textContent = String(qty);

      const inc = document.createElement("button");
      inc.type = "button";
      inc.textContent = "+";
      inc.setAttribute("aria-label", `Add one ${item.name}`);
      inc.addEventListener("click", () => updateCartItem(item.id, 1));

      controls.append(dec, count, inc);
      li.append(info, controls);
      listEl.append(li);
    });
  }

  // --- Native Modal <dialog> Controls & Light-Dismiss Fallback ---
  const cartDialog = document.getElementById("cart-dialog");
  const openCartBtn = document.getElementById("open-cart-btn");
  const closeCartBtn = document.getElementById("close-cart-btn");
  const cartBrowseLink = document.getElementById("cart-browse-link");

  const mobileNavDialog = document.getElementById("mobile-nav-dialog");
  const openMobileNavBtn = document.getElementById("open-mobile-nav-btn");
  const closeMobileNavBtn = document.getElementById("close-mobile-nav-btn");

  openCartBtn?.addEventListener("click", () => {
    const feedback = document.getElementById("order-feedback");
    if (feedback && Object.keys(state.cart).length > 0) {
      feedback.className = "form-feedback";
      feedback.textContent = "";
    }
    cartDialog?.showModal();
  });

  closeCartBtn?.addEventListener("click", () => cartDialog?.close());
  cartBrowseLink?.addEventListener("click", () => cartDialog?.close());

  openMobileNavBtn?.addEventListener("click", () => {
    mobileNavDialog?.showModal();
    openMobileNavBtn.setAttribute("aria-expanded", "true");
  });

  closeMobileNavBtn?.addEventListener("click", () => mobileNavDialog?.close());

  mobileNavDialog?.addEventListener("close", () => {
    openMobileNavBtn?.setAttribute("aria-expanded", "false");
  });

  mobileNavDialog?.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => mobileNavDialog.close());
  });

  // Fallback for browsers where <dialog closedby="any"> is unsupported
  [
    { dialog: cartDialog, panelSelector: ".cart-drawer__panel" },
    { dialog: mobileNavDialog, panelSelector: ".nav-drawer__panel" },
  ].forEach(({ dialog, panelSelector }) => {
    if (!dialog) return;
    let pressedOutside = false;
    const isOutside = (e) => {
      const panel = dialog.querySelector(panelSelector);
      if (!panel) return false;
      const r = panel.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    dialog.addEventListener("pointerdown", (e) => {
      pressedOutside = isOutside(e);
    });
    dialog.addEventListener("pointerup", (e) => {
      if (pressedOutside && isOutside(e)) dialog.close();
      pressedOutside = false;
    });
  });

  // --- Accessible Form Validation Sync (blur/input/submit) ---
  function linkErrorDesc(el, shown) {
    const errorId = el.dataset.error;
    if (!errorId) return;
    const ids = (el.getAttribute("aria-describedby") || "")
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) el.setAttribute("aria-describedby", ids.join(" "));
    else el.removeAttribute("aria-describedby");
  }

  function syncFieldValidity(el, markTouched = false) {
    if (!el.matches?.("input, textarea, select")) return true;
    if (markTouched) el.dataset.touched = "true";
    const isValid = el.checkValidity();
    const showInvalid = !isValid && (el.matches(":user-invalid") || el.dataset.touched === "true");
    el.classList.toggle("is-invalid-field", showInvalid);
    el.setAttribute("aria-invalid", showInvalid ? "true" : "false");
    linkErrorDesc(el, showInvalid);
    return isValid;
  }

  document.querySelectorAll("form input, form textarea, form select").forEach((el) => {
    el.setAttribute("aria-invalid", "false");
    el.addEventListener("blur", () => syncFieldValidity(el, true));
    el.addEventListener("input", () => {
      if (el.dataset.touched === "true" || el.classList.contains("is-invalid-field")) {
        syncFieldValidity(el, false);
      }
    });
  });

  function validateFormBeforeSubmit(form) {
    const controls = Array.from(form.querySelectorAll("input, textarea, select"));
    let firstInvalid = null;
    controls.forEach((el) => {
      const ok = syncFieldValidity(el, true);
      if (!ok && !firstInvalid) firstInvalid = el;
    });
    if (firstInvalid) {
      firstInvalid.focus();
      return false;
    }
    return true;
  }

  function setFeedback(el, type, message) {
    if (!el) return;
    el.className = `form-feedback ${type === "ok" ? "form-feedback--ok" : "form-feedback--error"}`;
    el.textContent = message;
  }

  // --- Order Checkout Submission ---
  const checkoutForm = document.getElementById("checkout-form");
  checkoutForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!validateFormBeforeSubmit(checkoutForm)) return;

    const items = Object.entries(state.cart)
      .map(([id, qty]) => ({ id: Number(id), qty: Number(qty) }))
      .filter((entry) => entry.qty > 0);
    if (items.length === 0) return;

    const btn = document.getElementById("order-submit");
    const feedback = document.getElementById("order-feedback");
    const originalLabel = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Placing Order…";

    try {
      const res = await fetch("/api/order", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: document.getElementById("ord-name").value,
          phone: document.getElementById("ord-phone").value,
          notes: document.getElementById("ord-notes").value,
          items,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setFeedback(feedback, "error", data.error || "Could not place your order. Please check your details.");
        return;
      }

      state.cart = {};
      saveCart();
      checkoutForm.reset();
      checkoutForm.querySelectorAll("input").forEach((el) => {
        delete el.dataset.touched;
        el.classList.remove("is-invalid-field");
        el.setAttribute("aria-invalid", "false");
      });
      syncCartUI();
      setFeedback(
        feedback,
        "ok",
        `Order #${data.order_id} confirmed for ${data.customer_name} · Total ₹${data.total_inr}. We will start brewing right away.`
      );
    } catch {
      setFeedback(feedback, "error", "Network error while sending your order. Please try again.");
    } finally {
      btn.disabled = false;
      btn.textContent = originalLabel;
    }
  });

  // --- Guest Feedback Star Rating & Submission ---
  const feedbackForm = document.getElementById("feedback-form");
  const ratingLabels = Array.from(document.querySelectorAll(".rating-star-label"));
  const ratingRadios = Array.from(document.querySelectorAll(".rating-radio"));

  function syncStarUI() {
    const checked = ratingRadios.find((r) => r.checked);
    const val = checked ? Number(checked.value) : 5;
    ratingLabels.forEach((lbl) => {
      lbl.classList.toggle("is-filled", Number(lbl.dataset.star) <= val);
    });
  }

  ratingRadios.forEach((radio) => radio.addEventListener("change", syncStarUI));
  syncStarUI();

  function renderFeedbackNote(fb) {
    const li = document.createElement("li");
    li.className = "feedback-note";

    const top = document.createElement("div");
    top.className = "feedback-note__top";

    const strong = document.createElement("strong");
    strong.textContent = fb.name;

    const ratingSpan = document.createElement("span");
    ratingSpan.className = "feedback-note__rating";
    ratingSpan.setAttribute("aria-label", `${fb.rating} out of 5 stars`);
    ratingSpan.textContent = `${fb.rating}/5 ★`;

    top.append(strong, ratingSpan);
    li.append(top);

    if (fb.favorite_item) {
      const fav = document.createElement("p");
      fav.className = "feedback-note__fav";
      fav.textContent = fb.favorite_item;
      li.append(fav);
    }

    const commentP = document.createElement("p");
    commentP.className = "feedback-note__text";
    commentP.textContent = fb.comment;
    li.append(commentP);
    return li;
  }

  feedbackForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!validateFormBeforeSubmit(feedbackForm)) return;

    const btn = document.getElementById("feedback-submit");
    const statusEl = document.getElementById("feedback-status");
    const listEl = document.getElementById("feedback-list");
    const emptyEl = document.getElementById("feedback-empty");
    const checked = ratingRadios.find((r) => r.checked);
    const originalLabel = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Posting Feedback…";

    try {
      const res = await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: document.getElementById("fb-name").value,
          rating: checked ? Number(checked.value) : 5,
          favorite_item: document.getElementById("fb-favorite").value,
          comment: document.getElementById("fb-comment").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setFeedback(statusEl, "error", data.error || "Could not post your feedback.");
        return;
      }

      if (data.item && listEl) {
        if (emptyEl) emptyEl.hidden = true;
        listEl.prepend(renderFeedbackNote(data.item));
        while (listEl.children.length > 4) {
          listEl.lastElementChild.remove();
        }
      }

      feedbackForm.reset();
      const rate5 = document.getElementById("fb-rate-5");
      if (rate5) rate5.checked = true;
      syncStarUI();
      feedbackForm.querySelectorAll("input, textarea, select").forEach((el) => {
        delete el.dataset.touched;
        el.classList.remove("is-invalid-field");
        el.setAttribute("aria-invalid", "false");
      });
      setFeedback(
        statusEl,
        "ok",
        data.message || "Thank you for sharing your visit with Brew Hut."
      );
    } catch {
      setFeedback(statusEl, "error", "Network error while sending feedback. Please try again.");
    } finally {
      btn.disabled = false;
      btn.textContent = originalLabel;
    }
  });

  // --- Contact Message Submission ---
  const contactForm = document.getElementById("contact-form");
  contactForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!validateFormBeforeSubmit(contactForm)) return;

    const btn = document.getElementById("contact-submit");
    const feedback = document.getElementById("contact-feedback");
    const originalLabel = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Sending…";

    try {
      const res = await fetch("/api/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: document.getElementById("cnt-name").value,
          email: document.getElementById("cnt-email").value,
          message: document.getElementById("cnt-message").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setFeedback(feedback, "error", data.error || "Could not send message.");
        return;
      }

      contactForm.reset();
      contactForm.querySelectorAll("input, textarea").forEach((el) => {
        delete el.dataset.touched;
        el.classList.remove("is-invalid-field");
        el.setAttribute("aria-invalid", "false");
      });
      setFeedback(feedback, "ok", data.message || "Thank you for writing to Brew Hut.");
    } catch {
      setFeedback(feedback, "error", "Network error while sending your message. Please try again.");
    } finally {
      btn.disabled = false;
      btn.textContent = originalLabel;
    }
  });

  // --- Moments Carousel ---
  const momentCards = Array.from(document.querySelectorAll(".moment-card"));
  const momentsTrack = document.getElementById("moments-track");
  const prevBtn = document.getElementById("carousel-prev");
  const nextBtn = document.getElementById("carousel-next");
  const toggleBtn = document.getElementById("carousel-toggle");
  const carouselStatus = document.getElementById("carousel-status");

  function renderCarousel(announce = false) {
    momentCards.forEach((card, idx) => {
      card.classList.toggle("is-featured", idx === state.carouselIndex);
    });
    if (announce && carouselStatus) {
      const title = momentCards[state.carouselIndex]?.querySelector("h3")?.textContent || "";
      carouselStatus.textContent = `Showing moment: ${title}`;
    }
  }

  function stepCarousel(delta, announce = true) {
    if (!momentCards.length) return;
    state.carouselIndex = (state.carouselIndex + delta + momentCards.length) % momentCards.length;
    renderCarousel(announce);
  }

  function startCarouselTimer() {
    stopCarouselTimer();
    if (state.carouselPaused || momentCards.length === 0) return;
    state.carouselTimer = window.setInterval(() => stepCarousel(1, false), 5500);
  }

  function stopCarouselTimer() {
    if (state.carouselTimer) {
      window.clearInterval(state.carouselTimer);
      state.carouselTimer = null;
    }
  }

  if (toggleBtn) {
    toggleBtn.textContent = state.carouselPaused ? "Play" : "Pause";
    toggleBtn.addEventListener("click", () => {
      state.carouselPaused = !state.carouselPaused;
      toggleBtn.textContent = state.carouselPaused ? "Play" : "Pause";
      if (state.carouselPaused) stopCarouselTimer();
      else startCarouselTimer();
    });
  }

  prevBtn?.addEventListener("click", () => {
    stepCarousel(-1, true);
    startCarouselTimer();
  });
  nextBtn?.addEventListener("click", () => {
    stepCarousel(1, true);
    startCarouselTimer();
  });

  momentsTrack?.addEventListener("mouseenter", stopCarouselTimer);
  momentsTrack?.addEventListener("mouseleave", startCarouselTimer);
  momentsTrack?.addEventListener("focusin", stopCarouselTimer);
  momentsTrack?.addEventListener("focusout", startCarouselTimer);

  // --- IntersectionObserver Scroll-Reveal (never leaves skipped sections hidden) ---
  const revealNodes = Array.from(document.querySelectorAll(".reveal-on-scroll"));
  const revealAll = () => revealNodes.forEach((node) => node.classList.add("is-visible"));

  if (!reducedMotion.matches && "IntersectionObserver" in window) {
    const revealVisibleOrAbove = () => {
      const limit = window.innerHeight * 1.05;
      revealNodes.forEach((node) => {
        if (!node.classList.contains("is-visible") && node.getBoundingClientRect().top <= limit) {
          node.classList.add("is-visible");
        }
      });
    };

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.05, rootMargin: "0px 0px 80px 0px" }
    );
    revealNodes.forEach((node) => observer.observe(node));
    revealVisibleOrAbove();
    window.addEventListener("scroll", revealVisibleOrAbove, { passive: true });
    window.addEventListener("hashchange", revealAll);
    document.querySelectorAll('a[href^="#"]').forEach((link) => {
      link.addEventListener("click", revealAll);
    });
  } else {
    revealAll();
  }

  renderCarousel(false);
  startCarouselTimer();
  loadMenuFromApi();
})();
