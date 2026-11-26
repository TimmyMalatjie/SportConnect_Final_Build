/* SportConnect post card — progressive enhancement.
 * Every action also works via plain form POST without JS. */
(function () {
  'use strict';

  function csrfToken(form) {
    var input = form.querySelector('input[name="csrfmiddlewaretoken"]');
    return input ? input.value : '';
  }

  /* ── Reactions: optimistic toggle via fetch, form fallback ── */
  function initReactions() {
    document.querySelectorAll('.sc-post-card__reaction-form').forEach(function (form) {
      form.addEventListener('submit', function (event) {
        if (!window.fetch) return; // let the normal POST happen
        event.preventDefault();
        var button = event.submitter;
        if (!button) return;
        var rtype = button.getAttribute('data-reaction');
        var wasActive = button.classList.contains('sc-post-card__reaction--active');

        // optimistic UI
        button.classList.toggle('sc-post-card__reaction--active', !wasActive);
        button.setAttribute('aria-pressed', String(!wasActive));

        fetch(form.action, {
          method: 'POST',
          headers: {
            'X-CSRFToken': csrfToken(form),
            'X-Requested-With': 'XMLHttpRequest',
          },
          body: new URLSearchParams({ reaction_type: rtype }),
          credentials: 'same-origin',
          redirect: 'manual',
        }).then(function (response) {
          if (!response.ok && response.type !== 'opaqueredirect') {
            // revert on hard failure
            button.classList.toggle('sc-post-card__reaction--active', wasActive);
            button.setAttribute('aria-pressed', String(wasActive));
          }
        }).catch(function () {
          button.classList.toggle('sc-post-card__reaction--active', wasActive);
          button.setAttribute('aria-pressed', String(wasActive));
        });
      });
    });
  }

  /* ── Carousel: dots + keyboard + counter ── */
  function initCarousels() {
    document.querySelectorAll('[data-carousel]').forEach(function (carousel) {
      var slides = carousel.querySelectorAll('.sc-post-card__slide');
      if (slides.length < 2) return;

      var wrap = carousel.closest('.sc-post-card__media');
      var dots = document.createElement('div');
      dots.className = 'sc-post-card__dots';
      var counter = document.createElement('span');
      counter.className = 'sc-post-card__counter';

      slides.forEach(function (_, i) {
        var dot = document.createElement('button');
        dot.type = 'button';
        dot.className = 'sc-post-card__dot' + (i === 0 ? ' sc-post-card__dot--active' : '');
        dot.setAttribute('aria-label', 'Go to slide ' + (i + 1));
        dot.addEventListener('click', function () {
          slides[i].scrollIntoView({ behavior: 'smooth', inline: 'start', block: 'nearest' });
        });
        dots.appendChild(dot);
      });

      wrap.appendChild(dots);
      wrap.appendChild(counter);

      var dotEls = dots.querySelectorAll('.sc-post-card__dot');
      function update() {
        var index = Math.round(carousel.scrollLeft / carousel.clientWidth);
        index = Math.max(0, Math.min(slides.length - 1, index));
        dotEls.forEach(function (d, i) {
          d.classList.toggle('sc-post-card__dot--active', i === index);
        });
        counter.textContent = (index + 1) + ' / ' + slides.length;
      }
      carousel.addEventListener('scroll', update, { passive: true });
      update();

      carousel.addEventListener('keydown', function (event) {
        var index = Math.round(carousel.scrollLeft / carousel.clientWidth);
        if (event.key === 'ArrowRight' && index < slides.length - 1) {
          slides[index + 1].scrollIntoView({ behavior: 'smooth', inline: 'start', block: 'nearest' });
        } else if (event.key === 'ArrowLeft' && index > 0) {
          slides[index - 1].scrollIntoView({ behavior: 'smooth', inline: 'start', block: 'nearest' });
        }
      });
      carousel.setAttribute('tabindex', '0');
    });
  }

  /* ── Before/after compare slider ── */
  function initCompareSliders() {
    document.querySelectorAll('[data-compare]').forEach(function (el) {
      function setPos(clientX) {
        var rect = el.getBoundingClientRect();
        var pct = ((clientX - rect.left) / rect.width) * 100;
        pct = Math.max(0, Math.min(100, pct));
        el.style.setProperty('--sc-compare-pos', pct + '%');
      }
      el.addEventListener('pointerdown', function (event) {
        el.setPointerCapture(event.pointerId);
        setPos(event.clientX);
      });
      el.addEventListener('pointermove', function (event) {
        if (event.buttons) setPos(event.clientX);
      });
    });
  }

  /* ── See more: reveal clamp toggle when text overflows ── */
  function initSeeMore() {
    document.querySelectorAll('.sc-post-card__text--clamp').forEach(function (text) {
      var btn = text.parentElement.querySelector('.sc-post-card__see-more');
      if (!btn) return;
      function check() {
        if (text.scrollHeight > text.clientHeight + 4) {
          btn.hidden = false;
        }
      }
      check();
      window.addEventListener('resize', check);
      btn.addEventListener('click', function () {
        text.classList.remove('sc-post-card__text--clamp');
        btn.hidden = true;
      });
    });
  }

  /* ── Options menus + repost popovers: close on outside click ── */
  function initDismissibles() {
    document.addEventListener('click', function (event) {
      document.querySelectorAll('.sc-post-card__options[open], .sc-post-card__repost[open]').forEach(function (el) {
        if (!el.contains(event.target)) el.removeAttribute('open');
      });
    });
  }

  /* ── Copy link ── */
  function initCopyLink() {
    document.querySelectorAll('.sc-post-card__copy-link').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var card = btn.closest('.sc-post-card');
        var link = card && card.querySelector('.sc-post-card__comment-form');
        // post detail URL: use the comment link or author link fallback
        var urlEl = card && card.querySelector('a[href*="/posts/"]');
        var url = urlEl ? urlEl.href.split('#')[0] : window.location.href;
        if (navigator.clipboard) {
          navigator.clipboard.writeText(url).then(function () {
            btn.textContent = '✓ Copied';
            setTimeout(function () { btn.textContent = '🔗 Copy link'; }, 1500);
          });
        }
      });
    });
  }

  function init() {
    initReactions();
    initCarousels();
    initCompareSliders();
    initSeeMore();
    initDismissibles();
    initCopyLink();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
