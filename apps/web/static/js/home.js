import { initializeUI } from './ui.js';
initializeUI();

const story = document.querySelector('[data-scroll-story]');
const gsap = window.gsap;
const ScrollTrigger = window.ScrollTrigger;

if (story && gsap && ScrollTrigger) {
  gsap.registerPlugin(ScrollTrigger);
  const stage = story.querySelector('.story-stage');
  const canvas = story.querySelector('.story-canvas');
  const scenes = [...story.querySelectorAll('[data-story-scene]')];
  const links = [...story.querySelectorAll('[data-story-go]')];
  const portraits = [...story.querySelectorAll('[data-story-portrait]')];
  const progress = story.querySelector('.story-progress > span');
  const nextLink = story.querySelector('[data-story-next]');
  const nextLabel = story.querySelector('[data-story-next-label]');
  const captions = portraits.map((portrait) => portrait.querySelector('figcaption'));
  const chapterTimes = [0, 1.85, 3.45, 5.05];
  const duration = 5.3;
  const teasers = [
    'Từ một ý tưởng đến đúng người.',
    'Đúng người rồi. Cùng cả đội đi tiếp.',
    'Chương tiếp theo là của bạn.',
    'Mọi thứ cho một chiến dịch KOC.',
  ];
  let active = -1;
  let scrollStory = null;

  function setChapter(index, pinned) {
    if (active === index && story.dataset.storyMode === (pinned ? 'pinned' : 'linear')) return;
    active = index;
    story.dataset.activeScene = String(index);
    story.dataset.storyMode = pinned ? 'pinned' : 'linear';
    if (index !== 0 || !pinned) {
      stage.style.setProperty('--hero-pointer-x', '0px');
      stage.style.setProperty('--hero-pointer-y', '0px');
    }
    links.forEach((link, current) => {
      if (current === index) link.setAttribute('aria-current', 'step');
      else link.removeAttribute('aria-current');
    });
    scenes.forEach((scene, current) => {
      const hidden = pinned && current !== index;
      if (hidden && scene.contains(document.activeElement))
        links[index].focus({ preventScroll: true });
      scene.inert = hidden;
      if (hidden) scene.setAttribute('aria-hidden', 'true');
      else scene.removeAttribute('aria-hidden');
    });
    story.querySelector('[data-story-number]').textContent = `0${index + 1}`;
    nextLabel.textContent = teasers[index];
    nextLink.href = index < 3 ? links[index + 1].href : '#giai-phap';
  }

  function goToChapter(index) {
    window.scrollTo({
      top:
        scrollStory.start +
        (chapterTimes[index] / duration) * (scrollStory.end - scrollStory.start),
      behavior: 'smooth',
    });
  }

  links.forEach((link, index) => {
    link.addEventListener('click', (event) => {
      if (!scrollStory) return;
      event.preventDefault();
      goToChapter(index);
    });
  });
  nextLink.addEventListener('click', (event) => {
    if (!scrollStory || active === 3) return;
    event.preventDefault();
    goToChapter(active + 1);
  });
  story.querySelector('[data-hero-next]').addEventListener('click', (event) => {
    if (!scrollStory) return;
    event.preventDefault();
    goToChapter(1);
  });

  function portraitPosition(chapter, index) {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const compact = width < 1150;
    const layout = getComputedStyle(canvas);
    const castingY = parseFloat(layout.getPropertyValue('--casting-photo-y'));
    const castingScale = parseFloat(layout.getPropertyValue('--casting-photo-scale'));
    const castingSideY = parseFloat(layout.getPropertyValue('--casting-side-y'));
    const castingSideScale = parseFloat(layout.getPropertyValue('--casting-side-scale'));
    const teamY =
      parseFloat(layout.getPropertyValue('--scene-content-top')) +
      parseFloat(layout.getPropertyValue('--team-photo-offset'));
    const teamScale = parseFloat(layout.getPropertyValue('--team-photo-scale'));
    const layouts = [
      [
        { x: width * .54, y: 34, rotation: -6, scale: compact ? .48 : .58 },
        {
          x: width - (compact ? 100 : 120),
          y: compact ? 60 : 52,
          rotation: 6,
          scale: compact ? .48 : .58,
        },
        {
          x: width - (compact ? 110 : 140),
          y: height - 150,
          rotation: -5,
          scale: compact ? .42 : .5,
        },
      ],
      [
        { x: width * 0.49, y: castingSideY, rotation: -12, scale: castingSideScale },
        { x: width * 0.65, y: castingY, rotation: 6, scale: castingScale },
        { x: width * 0.86, y: castingSideY + 8, rotation: 8, scale: castingSideScale * 0.88 },
      ],
      [
        { x: width / 2 - 105, y: teamY, rotation: -9, scale: teamScale },
        { x: width / 2 - 25, y: teamY + 5, rotation: 2, scale: teamScale },
        { x: width / 2 + 55, y: teamY, rotation: 9, scale: teamScale },
      ],
      [
        { x: width * 0.76, y: height * 0.45, rotation: -10, scale: 0.05 },
        {
          x: width * 0.76,
          y: height * 0.45,
          rotation: 6,
          scale: 0.05,
        },
        { x: width * 0.76, y: height * 0.45, rotation: 12, scale: 0.05 },
      ],
    ];
    return layouts[chapter][index];
  }

  function positionVars(chapter, index) {
    return Object.fromEntries(
      ['x', 'y', 'rotation', 'scale'].map((property) => [
        property,
        () => portraitPosition(chapter, index)[property],
      ]),
    );
  }

  const media = gsap.matchMedia();
  media.add(
    {
      desktop: '(min-width: 1024px) and (min-height: 760px)',
      reduced: '(prefers-reduced-motion: reduce)',
      all: 'all',
    },
    (context) => {
      const { desktop, reduced } = context.conditions;
      active = -1;
      if (!desktop || reduced) {
        setChapter(0, false);
        scenes.forEach((scene, index) => {
          ScrollTrigger.create({
            trigger: scene,
            start: 'top center',
            end: 'bottom center',
            onToggle: ({ isActive }) => {
              if (isActive) {
                setChapter(index, false);
                gsap.set(progress, { scaleX: (index + 1) / 4 });
              }
            },
          });
          if (!reduced && index > 0) {
            gsap.from(scene.querySelector('.story-scene-heading, .finale-copy'), {
              y: 25,
              duration: 0.65,
              ease: 'power2.out',
              scrollTrigger: { trigger: scene, start: 'top 90%', once: true },
            });
          }
        });
        return;
      }

      story.classList.add('is-pinned');
      setChapter(0, true);
      gsap.set(scenes.slice(1), { autoAlpha: 0 });
      gsap.set(story.querySelector('.story-cast'), {
        left: 0,
        top: 0,
        right: 'auto',
        bottom: 'auto',
        width: '100%',
        height: '100%',
        margin: 0,
      });
      gsap.set(portraits, {
        left: 0,
        top: 0,
        right: 'auto',
        bottom: 'auto',
        width: 170,
        rotate: '0deg',
        transformOrigin: 'top left',
      });
      const badges = [...story.querySelectorAll('.story-cast .ldb')];
      gsap.set(badges, { left: 0, top: 0, right: 'auto', bottom: 'auto' });

      const resetPointer = () => {
        stage.style.setProperty('--hero-pointer-x', '0px');
        stage.style.setProperty('--hero-pointer-y', '0px');
      };
      const movePointer = (event) => {
        if (active !== 0 || event.pointerType !== 'mouse') return;
        const bounds = stage.getBoundingClientRect();
        stage.style.setProperty(
          '--hero-pointer-x',
          `${(event.clientX / bounds.width - 0.5) * 12}px`,
        );
        stage.style.setProperty(
          '--hero-pointer-y',
          `${((event.clientY - bounds.top) / bounds.height - 0.5) * 10}px`,
        );
      };
      stage.addEventListener('pointermove', movePointer, { passive: true });
      stage.addEventListener('pointerleave', resetPointer);

      // All scenes share these three DOM portraits; scroll only changes their positions.
      const timeline = gsap.timeline({
        defaults: { ease: 'power2.inOut' },
        onUpdate: () => {
          const time = timeline.time();
          setChapter(time < 1.05 ? 0 : time < 2.65 ? 1 : time < 4.6 ? 2 : 3, true);
        },
      });
      portraits.forEach((portrait, index) => timeline.set(portrait, positionVars(0, index), 0));
      timeline.set(
        badges[0],
        {
          x: () => canvas.clientWidth * .52,
          y: () => canvas.clientHeight - 100,
        },
        0,
      );
      timeline.set(
        badges[1],
        {
          x: () => canvas.clientWidth * .61,
          y: 16,
        },
        0,
      );
      timeline.to(progress, { scaleX: 1, duration, ease: 'none' }, 0);
      timeline.to('.campaign-stripe', { xPercent: -3, rotation: 1, duration: 0.85 }, 0);
      timeline.to('.campaign-watermark', { xPercent: 12, duration: 0.85 }, 0);
      timeline.to(scenes[0], { autoAlpha: 0, y: -42, scale: 0.96, duration: 0.32 }, 0.6);
      timeline.to(badges, { autoAlpha: 0, y: '-=25', duration: 0.3 }, 0.6);
      timeline.fromTo(scenes[1], { y: 38 }, { autoAlpha: 1, y: 0, duration: 0.36 }, 0.98);
      timeline.from('.brief-paper', { x: -100, y: 40, rotation: -13, duration: 0.65 }, 0.98);
      timeline.from('.selection-caption', { autoAlpha: 0, y: 8, duration: 0.25 }, 1.3);
      timeline.from(
        '.selection-reasons li',
        { autoAlpha: 0, y: 15, duration: 0.25, stagger: 0.08 },
        1.25,
      );
      timeline.to(stage, { backgroundColor: '#f0f5ec', duration: 0.8 }, 0.65);
      timeline.to(scenes[1], { autoAlpha: 0, y: -40, duration: 0.32 }, 2.2);
      timeline.fromTo(scenes[2], { y: 35 }, { autoAlpha: 1, y: 0, duration: 0.36 }, 2.58);
      timeline.from(
        '.team-paper',
        {
          x: (index) => (index % 2 ? 85 : -85),
          y: 20,
          rotation: (index) => (index % 2 ? 9 : -9),
          duration: 0.65,
          stagger: 0.05,
        },
        2.58,
      );
      timeline.from('.campaign-paper', { y: 60, rotation: 6, duration: 0.6 }, 2.58);
      timeline.to(captions, { autoAlpha: 0, duration: 0.3 }, 2.2);
      timeline.to(stage, { backgroundColor: '#f8eff4', duration: 0.8 }, 2.25);
      timeline.to(scenes[2], { autoAlpha: 0, y: -38, duration: 0.32 }, 3.8);
      timeline.fromTo(scenes[3], { y: 35 }, { autoAlpha: 1, y: 0, duration: 0.4 }, 4.15);
      timeline.from('.finale-copy', { autoAlpha: 0, y: 20, duration: 0.4 }, 4.6);
      timeline.to(portraits, { autoAlpha: 0, duration: 0.4 }, 4.05);
      timeline.from('.finale-record', { x: 60, scale: 0.7, duration: 0.9 }, 4.15);
      timeline.from('.vinyl-disc', { x: -55, rotation: -100, duration: 0.9 }, 4.15);
      timeline.from('.record-sleeve', { y: 25, rotation: -16, duration: 0.9 }, 4.15);
      timeline.to(stage, { backgroundColor: '#fbf2e2', duration: 0.8 }, 3.85);
      for (let chapter = 1; chapter <= 3; chapter += 1) {
        portraits.forEach((portrait, index) => {
          timeline.to(
            portrait,
            { ...positionVars(chapter, index), duration: 0.9 },
            0.6 + (chapter - 1) * 1.6,
          );
        });
      }
      scrollStory = ScrollTrigger.create({
        id: 'home-story',
        trigger: story,
        animation: timeline,
        start: () => `top ${document.querySelector('.home-header').offsetHeight}px`,
        end: () => `+=${Math.round(window.innerHeight * 2.8)}`,
        pin: stage,
        scrub: 0.45,
        invalidateOnRefresh: true,
        anticipatePin: 1,
      });
      return () => {
        stage.removeEventListener('pointermove', movePointer);
        stage.removeEventListener('pointerleave', resetPointer);
        resetPointer();
        scrollStory = null;
        story.classList.remove('is-pinned');
        active = -1;
        setChapter(0, false);
      };
    },
    story,
  );

  document.fonts?.ready.then(() => ScrollTrigger.refresh());
  window.addEventListener('load', () => ScrollTrigger.refresh(), { once: true });
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) ScrollTrigger.refresh();
  });
}
