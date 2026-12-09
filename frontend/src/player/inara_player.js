/**
 * ALVIX Inara Lesson Player & Animated Teacher Avatar Engine
 * -------------------------------------------------------------
 * Modular Components:
 *   1. AvatarPlayer: Frame preloading, swapping (idle, wave, blink, mouth_open),
 *      CSS transforms (waving tilt, breathing scale, head tilt), reduced-motion support.
 *   2. IntroSequence: Center-stage 10-second introduction sequence with ALVIX branding,
 *      TTS speech (using phonetic pronunciation), live captions, skip button,
 *      and smooth 1s auto-transition to the slides.
 *   3. LecturePlayer: Cinematic full-width presentation player, corner avatar placement,
 *      slide skipping prevention (students cannot skip forward until narration ends),
 *      rendering for all dynamic slides (13+ slides), Web Audio / Web Speech mouth sync,
 *      drawer explanation synchronization, and watch-time telemetry.
 */

class AvatarPlayer {
    constructor(config = {}) {
        this.config = config;
        this.avatarName = config.avatar_name || "Inara";
        this.assets = config.assets || {};
        this.hasCustomAvatar = !!config.has_custom_avatar;
        this.currentFrame = 'idle';
        this.isWaving = false;
        this.isBlinking = false;
        this.isSpeaking = false;
        this.isPaused = false;
        this.waveTimer = null;
        this.blinkTimeout = null;
        this.blinkResetTimeout = null;
        this._destroyed = false;
        this.preloadedImages = {};
        this.registeredElements = [];

        // Check prefers-reduced-motion
        this.prefersReducedMotion = false;
        try {
            if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
                this.prefersReducedMotion = true;
            }
        } catch (e) {}

        this.init();
    }

    init() {
        this.preloadFrames();
        this.startBlinkLoop();
    }

    preloadFrames() {
        const frameKeys = ['idle', 'wave', 'blink', 'mouth_open'];
        frameKeys.forEach(key => {
            const url = this.assets[key];
            if (url) {
                const img = new Image();
                img.src = url;
                this.preloadedImages[key] = img;
            }
        });
    }

    registerElement(imgEl, role = 'corner') {
        if (!imgEl) return;
        if (!this.registeredElements.some(item => item.el === imgEl)) {
            this.registeredElements.push({ el: imgEl, role });
            this.updateElement(imgEl, this.currentFrame);
            if (!this.prefersReducedMotion && role === 'corner') {
                imgEl.classList.add('inara-breathing');
            }
        }
    }

    setFrame(frameKey) {
        if (this._destroyed) return;
        this.currentFrame = frameKey;
        this.registeredElements.forEach(item => {
            this.updateElement(item.el, frameKey);
        });
    }

    updateElement(imgEl, frameKey) {
        if (!imgEl) return;
        // Fallback rule: if frame is missing, fallback to idle
        const targetUrl = this.assets[frameKey] || this.assets['idle'];
        if (targetUrl && imgEl.src !== targetUrl) {
            imgEl.src = targetUrl;
        }
    }

    startWaving() {
        if (this.isWaving) return;
        this.isWaving = true;
        let toggle = false;

        this.registeredElements.forEach(item => {
            if (!this.prefersReducedMotion) {
                item.el.classList.add('inara-waving');
            }
        });

        clearInterval(this.waveTimer);
        this.waveTimer = setInterval(() => {
            if (this.isPaused) return;
            toggle = !toggle;
            if (toggle) {
                this.setFrame('wave');
            } else {
                this.setFrame(this.isSpeaking ? 'mouth_open' : 'idle');
            }
        }, 450);
    }

    stopWaving() {
        this.isWaving = false;
        clearInterval(this.waveTimer);
        this.registeredElements.forEach(item => {
            item.el.classList.remove('inara-waving');
        });
        this.setFrame(this.isSpeaking ? 'mouth_open' : 'idle');
    }

    startBlinkLoop() {
        const scheduleNext = () => {
            if (this._destroyed) return;
            // Blink every 3 to 5 seconds
            const delay = Math.random() * 2000 + 3000;
            this.blinkTimeout = setTimeout(() => {
                if (!this.isPaused && !this.isWaving) {
                    this.setFrame('blink');
                    this.blinkResetTimeout = setTimeout(() => {
                        if (!this.isWaving) {
                            this.setFrame(this.isSpeaking ? 'mouth_open' : 'idle');
                        }
                        scheduleNext();
                    }, 150);
                } else {
                    scheduleNext();
                }
            }, delay);
        };
        scheduleNext();
    }

    setSpeaking(speaking) {
        if (this._destroyed) return;
        this.isSpeaking = speaking;
        const cornerBadge = document.getElementById('inaraLectureAvatarContainer') || document.getElementById('aiTeacherAvatarContainer');
        const speechMsg = document.getElementById('avatarSpeechText');

        if (speaking) {
            if (cornerBadge) cornerBadge.classList.add('is-speaking');
            if (speechMsg) speechMsg.innerText = `${this.avatarName} Lecturing...`;
            if (!this.isWaving) this.setFrame('mouth_open');
        } else {
            if (cornerBadge) cornerBadge.classList.remove('is-speaking');
            if (speechMsg) speechMsg.innerText = "Ready to teach";
            if (!this.isWaving) this.setFrame('idle');
        }
    }

    setHeadTilt(direction) {
        if (this.prefersReducedMotion) return;
        this.registeredElements.forEach(item => {
            item.el.classList.remove('inara-tilt-left', 'inara-tilt-right');
            if (direction === 'left') item.el.classList.add('inara-tilt-left');
            if (direction === 'right') item.el.classList.add('inara-tilt-right');
        });
        setTimeout(() => {
            this.registeredElements.forEach(item => {
                item.el.classList.remove('inara-tilt-left', 'inara-tilt-right');
            });
        }, 650);
    }

    pause() {
        this.isPaused = true;
        this.setSpeaking(false);
        this.registeredElements.forEach(item => {
            item.el.style.animationPlayState = 'paused';
        });
    }

    resume() {
        this.isPaused = false;
        this.registeredElements.forEach(item => {
            item.el.style.animationPlayState = 'running';
        });
    }

    // Teardown for single-page apps (React unmount). Stops every timer; no visual change.
    destroy() {
        this._destroyed = true;
        clearInterval(this.waveTimer);
        clearTimeout(this.blinkTimeout);
        clearTimeout(this.blinkResetTimeout);
        this.registeredElements = [];
    }
}


class IntroSequence {
    constructor(avatarPlayer, config = {}, onComplete = null) {
        this.avatar = avatarPlayer;
        this.config = config;
        this.onComplete = onComplete;
        this.isCompleted = false;
        this.introTimer = null;
        this.autoStartTimer = null;
        this.speakRetryTimer = null;
        this.stageHideTimer = null;
        this._destroyed = false;
        this._onStartClick = (e) => {
            e.stopPropagation();
            this.play();
        };
        this._onSkipClick = (e) => {
            e.stopPropagation();
            this.finishIntro(true);
        };

        this.stageEl = document.getElementById('inaraIntroStage');
        this.avatarWrapper = document.getElementById('inaraIntroAvatarWrapper');
        this.captionsBox = document.getElementById('introCaptionsText');
        this.btnStart = document.getElementById('btnStartIntro');
        this.btnSkip = document.getElementById('btnSkipIntro');
        this.cornerContainer = document.getElementById('inaraLectureAvatarContainer') || document.getElementById('aiTeacherAvatarContainer');

        this.spokenText = config.intro_spoken || "";
        this.displayText = config.intro_display || "";
        this.avatarNameSpoken = config.avatar_name_spoken || config.avatar_name || "Inara";

        this.init();
    }

    init() {
        if (this.btnStart) {
            this.btnStart.addEventListener('click', this._onStartClick);
        }
        if (this.btnSkip) {
            this.btnSkip.addEventListener('click', this._onSkipClick);
        }

        // Auto-start intro 600ms after load
        this.autoStartTimer = setTimeout(() => {
            if (!this.isCompleted) {
                this.play();
            }
        }, 600);
    }

    play() {
        if (this.isCompleted) return;
        if (this.btnStart) {
            this.btnStart.classList.add('d-none');
        }
        if (this.captionsBox) {
            this.captionsBox.innerText = `"${this.displayText}"`;
        }

        // Start waving animation & mouth sync
        this.avatar.startWaving();
        this.avatar.setSpeaking(true);

        // Strict 10-second intro rule: Inara introduces herself in 10 seconds of lecture start,
        // then transitions automatically to the slides!
        if (this.introTimer) clearTimeout(this.introTimer);
        this.introTimer = setTimeout(() => {
            this.finishIntro(false);
        }, 10000);

        this.speakText(this.spokenText, () => {
            if (this.introTimer) clearTimeout(this.introTimer);
            this.finishIntro(false);
        });
    }

    speakText(text, onEnded) {
        if (!('speechSynthesis' in window)) {
            setTimeout(onEnded, 4500);
            return;
        }

        try {
            window.speechSynthesis.cancel();
            if (window.speechSynthesis.paused) {
                window.speechSynthesis.resume();
            }
        } catch (e) {}

        const executeSpeak = () => {
            if (this._destroyed) return;
            const utterance = new SpeechSynthesisUtterance(text);
            const voices = window.speechSynthesis.getVoices();

            // Prioritize natural female English voices
            const isFemale = (v) => {
                const n = (v.name || '').toLowerCase();
                if (['david', 'guy', 'george', 'mark', 'michael', 'paul', 'james'].some(m => n.includes(m))) return false;
                return ['female', 'jenny', 'aria', 'zira', 'samantha', 'victoria', 'karen', 'moira', 'natural', 'google us english'].some(h => n.includes(h));
            };

            const selectedVoice = voices.find(v => v.lang.startsWith('en') && isFemale(v)) ||
                                  voices.find(v => v.lang.startsWith('en') && !['david', 'guy'].some(m => (v.name||'').toLowerCase().includes(m))) ||
                                  voices.find(v => v.lang.startsWith('en')) ||
                                  voices[0];

            if (selectedVoice) utterance.voice = selectedVoice;
            utterance.rate = 1.05; // Slightly brisk pacing to fit smoothly within 10s
            utterance.pitch = 1.05;

            // Word-boundary mouth sync
            let mouthTimer = null;
            utterance.onboundary = (e) => {
                if (this._destroyed) return;
                if (e.name === 'word') {
                    const introImg = document.getElementById('introAvatarImg');
                    if (introImg) {
                        this.avatar.updateElement(introImg, 'mouth_open');
                        clearTimeout(mouthTimer);
                        mouthTimer = setTimeout(() => {
                            this.avatar.updateElement(introImg, 'wave');
                        }, 130);
                    }
                }
            };

            utterance.onend = () => {
                if (this._destroyed) return;
                this.avatar.setSpeaking(false);
                this.avatar.stopWaving();
                if (onEnded) onEnded();
            };

            utterance.onerror = (err) => {
                if (this._destroyed) return;
                console.warn("SpeechSynthesis notice during intro:", err);
                this.avatar.setSpeaking(false);
                this.avatar.stopWaving();
                if (onEnded) onEnded();
            };

            try {
                window.speechSynthesis.speak(utterance);
            } catch (err) {
                if (onEnded) onEnded();
            }
        };

        const voices = window.speechSynthesis.getVoices();
        if (!voices || voices.length === 0) {
            window.speechSynthesis.onvoiceschanged = () => {
                executeSpeak();
                window.speechSynthesis.onvoiceschanged = null;
            };
            this.speakRetryTimer = setTimeout(executeSpeak, 250);
        } else {
            executeSpeak();
        }
    }

    finishIntro(skipped = false) {
        if (this.isCompleted) return;
        this.isCompleted = true;

        if (this.introTimer) {
            clearTimeout(this.introTimer);
            this.introTimer = null;
        }

        if (skipped && 'speechSynthesis' in window) {
            try { window.speechSynthesis.cancel(); } catch (e) {}
        }

        this.avatar.stopWaving();
        this.avatar.setSpeaking(false);

        // Smooth 1-second transition: Inara shrinks and moves from center to bottom-right corner
        if (this.stageEl) {
            this.stageEl.classList.add('inara-stage-transitioning');
            this.stageHideTimer = setTimeout(() => {
                this.stageEl.classList.add('d-none');
            }, 950);
        }

        if (this.cornerContainer) {
            this.cornerContainer.classList.remove('is-hidden');
            this.cornerContainer.classList.remove('d-none');
        }

        if (this.onComplete) {
            this.onComplete();
        }
    }

    // Teardown for single-page apps (React unmount): stops speech and timers, removes listeners.
    destroy() {
        this._destroyed = true;
        this.isCompleted = true;
        clearTimeout(this.introTimer);
        clearTimeout(this.autoStartTimer);
        clearTimeout(this.speakRetryTimer);
        clearTimeout(this.stageHideTimer);
        if (this.btnStart) this.btnStart.removeEventListener('click', this._onStartClick);
        if (this.btnSkip) this.btnSkip.removeEventListener('click', this._onSkipClick);
        if ('speechSynthesis' in window) {
            try {
                window.speechSynthesis.onvoiceschanged = null;
                window.speechSynthesis.cancel();
            } catch (e) {}
        }
    }
}


class LecturePlayer {
    constructor(avatarPlayer, options = {}) {
        this.avatar = avatarPlayer;
        this.slidesList = options.slidesList || [];
        this.lessonTitle = options.lessonTitle || "Masterclass Lecture";
        this.courseTitle = options.courseTitle || "Academic Course";
        this.dayNum = options.dayNum || 1;
        this.csrfToken = options.csrfToken || "";
        this.watchTimeUrl = options.watchTimeUrl || "";

        this.totalSlides = Math.max(1, this.slidesList.length || 13);
        this.currentIdx = 0;
        this.isPlaying = false;
        this.isMuted = false;
        this.playbackSpeed = 1.0;
        this.autoAdvanceTimeout = null;
        this.watchdogTimer = null;
        this.mutedTickerTimer = null;
        // Narration session id. Jumping to a slide cancels the old speech; the browser then fires
        // the old utterance's onerror/onend *after* the jump, which used to count as "slide
        // finished" and auto-advance again (and again), so a jump never landed on the chosen slide.
        // Handlers of a superseded narration compare their id and do nothing.
        this.narrationId = 0;

        // Slide skipping prevention:
        // Student CANNOT skip forward until narration ends for current slide
        this.completedSlides = new Set();
        this.canAdvance = false;

        // Native HTML5 Audio & Web Audio API
        this.lectureAudio = new Audio();
        this.lectureAudio.preload = 'auto';
        this.audioCtx = null;
        this.analyser = null;
        this.sourceNode = null;
        this.rafId = null;

        // Estimated slide durations
        this.slideDurations = this.slidesList.map(s => {
            const words = (s.narration || '').split(/\s+/).filter(Boolean).length;
            return Math.max(12.0, Math.round((words / 2.3) * 10) / 10 + 2.0);
        });
        if (this.slideDurations.length === 0) {
            this.slideDurations = [12.0];
        }
        this.totalDurationSeconds = Math.max(60, this.slideDurations.reduce((a, b) => a + b, 0));

        // UI references
        this.slideViewport = document.getElementById('slideViewport');
        this.playOverlay = document.getElementById('playOverlay');
        this.mainPlayPauseBtn = document.getElementById('mainPlayPauseBtn');
        this.mainPlayIcon = document.getElementById('mainPlayIcon');
        this.prevSlideBtn = document.getElementById('prevSlideBtn');
        this.nextSlideBtn = document.getElementById('nextSlideBtn');
        this.replaySlideBtn = document.getElementById('replaySlideBtn');
        this.currentSlideNum = document.getElementById('currentSlideNum');
        this.totalSlidesNum = document.getElementById('totalSlidesNum');
        this.slideProgressBar = document.getElementById('slideProgressBar');
        this.videoTimeCounter = document.getElementById('videoTimeCounter');
        this.soundWave = document.getElementById('soundWave');
        this.playerStatus = document.getElementById('playerStatus');
        this.captionText = document.getElementById('captionText');
        this.muteToggleBtn = document.getElementById('muteToggleBtn');
        this.muteIcon = document.getElementById('muteIcon');
        this.completionOverlay = document.getElementById('completionOverlay');
        this.replayFullBtn = document.getElementById('replayFullBtn');
        this.speedLabel = document.getElementById('speedLabel');
        this.captionsToggleBtn = document.getElementById('captionsToggleBtn');
        this.captionBar = document.getElementById('captionBar');

        // Watch-Time Tracking
        this.lastActivityTime = Date.now();
        this.accumulatedWatchSec = 0;
        this.watchTimeInterval = null;

        // Registered DOM listeners, removed by destroy()
        this._listeners = [];
        this._destroyed = false;

        this.init();
    }

    _listen(target, type, handler, options) {
        target.addEventListener(type, handler, options);
        this._listeners.push([target, type, handler, options]);
    }

    init() {
        if (this.totalSlidesNum) this.totalSlidesNum.innerText = this.totalSlides;
        this.bindEvents();
        this.setupAudioAnalysis();
        this.setupWatchTimeTracker();
        this.buildSlideDots();
        this.renderSlide(0);
        this.updateSlideNavigationState();
        this.updateVideoProgress(0);
    }

    setupAudioAnalysis() {
        try {
            const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
            if (!AudioCtxClass) return;

            const initCtx = () => {
                if (!this.audioCtx) {
                    this.audioCtx = new AudioCtxClass();
                    this.analyser = this.audioCtx.createAnalyser();
                    this.analyser.fftSize = 256;
                    this.sourceNode = this.audioCtx.createMediaElementSource(this.lectureAudio);
                    this.sourceNode.connect(this.analyser);
                    this.analyser.connect(this.audioCtx.destination);
                }
                if (this.audioCtx.state === 'suspended') {
                    this.audioCtx.resume();
                }
            };

            const dataArray = new Uint8Array(128);
            const checkVolume = () => {
                if (!this.isPlaying || this.isMuted || this.lectureAudio.paused || this.lectureAudio.ended) {
                    this.avatar.setFrame('idle');
                    return;
                }
                if (this.analyser) {
                    this.analyser.getByteFrequencyData(dataArray);
                    let sum = 0;
                    for (let i = 0; i < dataArray.length; i++) sum += dataArray[i];
                    const avg = sum / dataArray.length;

                    // Swap mouth based on volume threshold
                    if (avg > 18) {
                        this.avatar.setFrame('mouth_open');
                    } else {
                        this.avatar.setFrame('idle');
                    }
                }
                this.rafId = requestAnimationFrame(checkVolume);
            };

            this._listen(this.lectureAudio, 'play', () => {
                initCtx();
                cancelAnimationFrame(this.rafId);
                this.rafId = requestAnimationFrame(checkVolume);
            });

            this._listen(this.lectureAudio, 'pause', () => {
                cancelAnimationFrame(this.rafId);
                this.avatar.setFrame('idle');
            });

            this._listen(this.lectureAudio, 'ended', () => {
                cancelAnimationFrame(this.rafId);
                this.avatar.setFrame('idle');
                if (this.isPlaying) this.onSlideFinished();
            });

            this._listen(this.lectureAudio, 'timeupdate', () => {
                if (!this.isPlaying || this.isMuted) return;
                if (this.lectureAudio.duration) this.penAtFraction(this.lectureAudio.currentTime / this.lectureAudio.duration);
                this.updateVideoProgress(this.lectureAudio.currentTime);
            });

            this._listen(this.lectureAudio, 'error', (e) => {
                // Ignore errors from a source we already left (e.g. src cleared on teardown/jump).
                if (this._destroyed || !this.isPlaying || !this.lectureAudio.getAttribute('src')) return;
                console.warn("Lecture audio file failed to load, switching to speech fallback:", e);
                const slide = this.slidesList[this.currentIdx] || {};
                this.playWithWebSpeech(slide.narration || '');
            });
        } catch (e) {
            console.warn("Web Audio API AnalyserNode note:", e);
        }
    }

    playTransitionChime() {
        try {
            const AudioCtx = window.AudioContext || window.webkitAudioContext;
            if (!AudioCtx) return;
            const ctx = new AudioCtx();
            if (ctx.state === 'suspended') ctx.resume();
            const osc = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.connect(gain);
            gain.connect(ctx.destination);
            osc.type = 'sine';
            osc.frequency.setValueAtTime(520, ctx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(780, ctx.currentTime + 0.15);
            gain.gain.setValueAtTime(0.06, ctx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.18);
            osc.start();
            osc.stop(ctx.currentTime + 0.2);
        } catch (e) {}
    }

    updateSlideNavigationState() {
        // Full Slide Jumping: student can freely jump between any slides!
        if (this.nextSlideBtn) {
            const isLast = (this.currentIdx >= this.totalSlides - 1);
            this.nextSlideBtn.disabled = isLast;
            this.nextSlideBtn.classList.toggle('disabled', isLast);
            this.nextSlideBtn.classList.toggle('opacity-50', isLast);
            this.nextSlideBtn.style.cursor = isLast ? 'default' : 'pointer';
            this.nextSlideBtn.title = isLast ? 'Final slide reached' : 'Jump to Next Slide';
        }

        if (this.prevSlideBtn) {
            const isFirst = (this.currentIdx === 0);
            this.prevSlideBtn.disabled = isFirst;
            this.prevSlideBtn.classList.toggle('disabled', isFirst);
            this.prevSlideBtn.classList.toggle('opacity-50', isFirst);
            this.prevSlideBtn.style.cursor = isFirst ? 'default' : 'pointer';
            this.prevSlideBtn.title = isFirst ? 'First slide' : 'Jump to Previous Slide';
        }

        // All slide dots are clickable and jump directly to that slide!
        const dots = document.querySelectorAll('.slide-dot');
        dots.forEach((dot, idx) => {
            dot.classList.toggle('active', idx === this.currentIdx);
            dot.classList.remove('locked', 'opacity-50');
            dot.style.cursor = 'pointer';
            dot.title = `Jump to Slide ${idx + 1}`;
        });
    }

    showSkipLockedToast() {
        if (this.playerStatus) {
            this.playerStatus.innerHTML = `<span class="text-danger fw-bold"><i class="bi bi-lock-fill me-1"></i>Please listen to the current slide narration before advancing</span>`;
            setTimeout(() => {
                if (this.playerStatus) {
                    this.playerStatus.innerText = this.isPlaying ? `${this.avatar.avatarName} Lecturing (Slide ${this.currentIdx + 1} of ${this.totalSlides})` : `Slide ${this.currentIdx + 1} of ${this.totalSlides}`;
                }
            }, 3000);
        }
    }

    renderSlide(idx) {
        if (!this.slidesList || this.slidesList.length === 0) return;
        const rawSlide = this.slidesList[idx] || {};
        // Slide text is data, never markup.
        const slide = JSON.parse(JSON.stringify(rawSlide, (key, value) => (typeof value === 'string'
            ? value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
            : value)));
        const type = slide.type || 'cover';
        // Slide pictures come only from this site's static/media files (or https).
        const imageUrl = /^(\/static\/|\/media\/|https:\/\/)/.test(slide.image_url || '') ? slide.image_url : '';
        const imageAlt = slide.image_alt || slide.title || '';

        let html = '';

        if (slide.layout === 'teaching') {
            html = this.renderTeachingSlide(slide, idx, imageUrl, imageAlt);
        } else if (type === 'cover') {
            const pts = slide.key_points || slide.bullet_points || slide.points || [];
            let ptsHtml = '';
            if (pts.length > 0) {
                ptsHtml = `
                    <div class="row g-2 justify-content-center text-start my-2 mx-auto" style="max-width: 780px;">
                        ${pts.map(p => `
                            <div class="col-md-4">
                                <div class="p-2 rounded-3 bg-black bg-opacity-25 border border-warning border-opacity-25 text-light small h-100">
                                    <i class="bi bi-check2-circle text-warning me-1"></i> ${p}
                                </div>
                            </div>
                        `).join('')}
                    </div>
                `;
            }

            html = `
                <div class="h-100 d-flex flex-column justify-content-between slide-fade-in text-center p-3 p-md-4 rounded-4" style="background: linear-gradient(135deg, #064E3B 0%, #022C22 100%); border: 3px solid #D4AF37; box-shadow: 0 10px 30px rgba(6,78,59,0.35);">
                    <div class="d-flex justify-content-between align-items-center">
                        <span class="badge px-3 py-1 fw-bold" style="background: #D4AF37; color: #064E3B; font-size: 0.75rem;">
                            ${slide.badge || `ALVIX MASTER LECTURE SERIES • DAY ${this.dayNum}`}
                        </span>
                        <span class="text-white-50 small fw-bold">16:9 MASTERCLASS FORMAT</span>
                    </div>

                    <div class="my-auto py-2">
                        ${imageUrl ? `<img src="${imageUrl}" alt="${imageAlt}" class="slide-cover-image rounded-3 mb-3 shadow" style="max-height: 120px; max-width: 220px; object-fit: cover; border: 2px solid #D4AF37;" loading="lazy">` : ''}
                        <h1 class="display-6 fw-bold text-white mb-2" style="letter-spacing: -0.5px; text-shadow: 0 2px 10px rgba(0,0,0,0.4);">
                            ${slide.title || this.lessonTitle}
                        </h1>
                        <h5 class="fw-semibold mb-2" style="color: #FEF9E7;">
                            Curriculum Track: ${slide.course_name || this.courseTitle}
                        </h5>
                        <p class="text-white-50 small mx-auto mb-2" style="max-width: 680px;">
                            ${slide.subtitle || 'Comprehensive University Masterclass & Architectural Blueprint'}
                        </p>
                        ${ptsHtml}
                    </div>

                    <div class="text-white-50 small border-top border-warning border-opacity-25 pt-2 d-flex justify-content-between">
                        <span>ALVIX AI ACADEMY</span>
                        <span>DAY ${this.dayNum}: ${this.lessonTitle}</span>
                    </div>
                </div>
            `;
        } else if (type === 'concepts' || (slide.concept_1 && slide.concept_2)) {
            const c1 = slide.concept_1 || { name: 'Core Foundations', points: [] };
            const c2 = slide.concept_2 || { name: 'System Mechanics', points: [] };
            const c3 = slide.concept_3 || { name: 'Contract Enforcement', points: [] };

            html = `
                <div class="h-100 d-flex flex-column justify-content-between slide-fade-in p-3 p-md-4 rounded-4 bg-white" style="border: 2px solid #D4AF37;">
                    <div class="d-flex justify-content-between align-items-center border-bottom pb-2 mb-2">
                        <span class="badge px-3 py-1 fw-bold" style="background: #064E3B; color: #D4AF37;">${slide.badge || 'THEORETICAL FOUNDATIONS'}</span>
                        <span class="badge bg-light text-dark border">Slide ${idx + 1} of ${this.totalSlides}</span>
                    </div>
                    <h4 class="fw-bold text-success mb-3">${slide.title || 'Theoretical Mechanics'}</h4>
                    <div class="row g-3 my-auto">
                        <div class="col-md-4">
                            <div class="card h-100 p-3 bg-light border-0 rounded-3 shadow-xs" style="border-left: 4px solid #064E3B !important;">
                                <h6 class="fw-bold text-success mb-2">${c1.name}</h6>
                                <ul class="list-unstyled mb-0 small text-dark">${(c1.points || []).map(p => `<li class="mb-1">• ${p}</li>`).join('')}</ul>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card h-100 p-3 bg-light border-0 rounded-3 shadow-xs" style="border-left: 4px solid #106E53 !important;">
                                <h6 class="fw-bold text-success mb-2">${c2.name}</h6>
                                <ul class="list-unstyled mb-0 small text-dark">${(c2.points || []).map(p => `<li class="mb-1">• ${p}</li>`).join('')}</ul>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card h-100 p-3 bg-light border-0 rounded-3 shadow-xs" style="border-left: 4px solid #D4AF37 !important;">
                                <h6 class="fw-bold text-success mb-2">${c3.name}</h6>
                                <ul class="list-unstyled mb-0 small text-dark">${(c3.points || []).map(p => `<li class="mb-1">• ${p}</li>`).join('')}</ul>
                            </div>
                        </div>
                    </div>
                    <div class="text-muted small pt-2 border-top d-flex justify-content-between">
                        <span>Day ${this.dayNum}: ${this.lessonTitle.replace(/^Day \d+:\s*/i, '')}</span>
                        <span>ALVIX Academic Curriculum</span>
                    </div>
                </div>
            `;
        } else {
            // General Dynamic Slide Renderer (Architecture, Code, Academic, Enterprise, Complexity, Labs, etc.)
            const rawPoints = slide.points || slide.key_points || slide.bullet_points || slide.architecture_layers || slide.learning_objectives || slide.checkpoints || slide.pro_tips || [];
            let pointsHtml = '';
            if (Array.isArray(rawPoints) && rawPoints.length > 0) {
                pointsHtml = rawPoints.map((p, pIdx) => {
                    const textVal = typeof p === 'object' ? (p.name ? `${p.name}: ${(p.points||[]).join(', ')}` : JSON.stringify(p)) : p;
                    return `
                        <li class="d-flex align-items-start gap-2 mb-2 p-2 rounded-2 bg-light border border-light-subtle">
                            <span class="badge rounded-pill bg-success-subtle text-success border border-success fw-bold" style="font-size: 0.75rem;">${pIdx + 1}</span>
                            <span class="text-dark small fw-medium" style="line-height: 1.5;">${textVal}</span>
                        </li>
                    `;
                }).join('');
            } else if (slide.teacher_briefing) {
                pointsHtml = `<div class="p-3 bg-light rounded-3 text-secondary small" style="line-height: 1.6;">${slide.teacher_briefing}</div>`;
            } else {
                pointsHtml = `<div class="p-3 bg-light rounded-3 text-secondary small">Comprehensive exploration and industry best practices for this unit.</div>`;
            }

            const codeVal = slide.code || slide.code_snippet || '';
            const diagramVal = slide.diagram || slide.data_flow || '';
            const steps = Array.isArray(slide.visual_steps) ? slide.visual_steps : [];
            let rightBlockHtml = '';
            let leftColClass = 'col-lg-6';
            if (codeVal) {
                rightBlockHtml = `
                    <div class="col-lg-6">
                        <div class="rounded-3 shadow-sm overflow-hidden h-100" style="background: #0F172A; border: 1.5px solid #D4AF37;">
                            <div class="d-flex align-items-center justify-content-between px-3 py-1 bg-black bg-opacity-50 border-bottom border-secondary">
                                <span class="text-warning small font-monospace"><i class="bi bi-code-slash me-1"></i>${slide.code_title || 'Blueprint Pattern'}</span>
                                <span class="badge bg-dark text-warning border border-warning" style="font-size: 0.7rem;">Executable</span>
                            </div>
                            <pre class="slide-code-box mb-0 p-3 text-warning font-monospace" style="font-size: 0.82rem; max-height: 270px; overflow-y: auto;">${codeVal}</pre>
                        </div>
                    </div>
                `;
            } else if (steps.length > 0) {
                rightBlockHtml = `
                    <div class="col-lg-6">
                        <div class="h-100 p-3 rounded-3 bg-light border border-success-subtle" style="border-left: 4px solid #D4AF37 !important;">
                            <div class="text-success fw-bold small mb-2"><i class="bi bi-diagram-3-fill me-1 text-warning"></i>Step-by-step workflow</div>
                            ${steps.map((step, sIdx) => `
                                <div class="d-flex align-items-center gap-2">
                                    <span class="d-inline-flex align-items-center justify-content-center rounded-circle fw-bold flex-shrink-0" style="width: 28px; height: 28px; background: #064E3B; color: #D4AF37; font-size: 0.8rem;">${sIdx + 1}</span>
                                    <div class="flex-grow-1 p-2 rounded-2 bg-white border shadow-sm small fw-semibold text-dark">${step}</div>
                                </div>
                                ${sIdx < steps.length - 1 ? '<div class="text-warning ps-2" style="line-height: 1;"><i class="bi bi-arrow-down"></i></div>' : ''}
                            `).join('')}
                        </div>
                    </div>
                `;
            } else if (diagramVal) {
                rightBlockHtml = `
                    <div class="col-lg-6">
                        <div class="rounded-3 shadow-sm overflow-hidden h-100 p-3 bg-light border border-success-subtle" style="border-left: 4px solid #D4AF37 !important;">
                            <div class="d-flex align-items-center justify-content-between pb-2 mb-2 border-bottom border-secondary-subtle">
                                <span class="text-success fw-bold small"><i class="bi bi-diagram-3-fill me-1 text-warning"></i>Execution Data Flow</span>
                                <span class="badge bg-success-subtle text-success border border-success" style="font-size: 0.7rem;">System Architecture</span>
                            </div>
                            <div class="p-3 bg-white rounded-2 border shadow-sm text-secondary small" style="line-height: 1.6; white-space: pre-line;">
                                <i class="bi bi-bezier2 me-1 text-primary"></i> ${diagramVal}
                            </div>
                        </div>
                    </div>
                `;
            } else if (imageUrl) {
                leftColClass = 'col-lg-7';
                rightBlockHtml = `
                    <div class="col-lg-5">
                        <figure class="h-100 m-0 d-flex align-items-center justify-content-center p-2 rounded-3 bg-light border border-success-subtle">
                            <img src="${imageUrl}" alt="${imageAlt}" class="img-fluid rounded-3 slide-topic-image" style="max-height: 260px; object-fit: contain;" loading="lazy">
                        </figure>
                    </div>
                `;
            }

            html = `
                <div class="h-100 d-flex flex-column justify-content-between slide-fade-in">
                    <div>
                        <div class="d-flex justify-content-between align-items-center mb-2 pb-1 border-bottom">
                            <span class="badge px-3 py-1 fw-bold" style="background: #064E3B; color: #D4AF37; font-size: 0.75rem;">
                                ${slide.badge || `MODULE ${idx + 1}`}
                            </span>
                            <span class="badge bg-light text-dark border">Slide ${idx + 1} of ${this.totalSlides}</span>
                        </div>
                        <h4 class="fw-bold text-success mb-3">${slide.title || `Concept Exploration ${idx + 1}`}</h4>
                        <div class="row g-3 align-items-stretch">
                            <div class="${rightBlockHtml ? leftColClass : 'col-12'}">
                                <ul class="list-unstyled mb-0">${pointsHtml}</ul>
                            </div>
                            ${rightBlockHtml}
                        </div>
                    </div>
                    <div class="border-top pt-2 mt-2 d-flex justify-content-between align-items-center text-muted small">
                        <span>ALVIX Masterclass Series • Day ${this.dayNum}</span>
                        <span>${this.lessonTitle}</span>
                    </div>
                </div>
            `;
        }

        if (this.slideViewport) this.slideViewport.innerHTML = html;
        this.penSetup(rawSlide);
        if (this.currentSlideNum) this.currentSlideNum.innerText = idx + 1;

        const progressPercent = Math.round(((idx + 1) / this.totalSlides) * 100);
        if (this.slideProgressBar) this.slideProgressBar.style.width = `${progressPercent}%`;

        // Update active dot in dots list
        const dots = document.querySelectorAll('.slide-dot');
        dots.forEach((dot, dotIdx) => {
            dot.classList.toggle('active', dotIdx === idx);
        });

        // Update live caption
        if (this.captionText) {
            const narration = rawSlide.narration || `Lecture content for slide ${idx + 1}.`;
            this.captionText.innerText = narration;
        }

        // Synchronize Slide Explanation Drawer with current slide
        if (typeof window.updateExplanationContent === 'function') {
            window.updateExplanationContent(idx);
        }
    }

    // Layout of the lecture decks built by the backend (`slide.layout === 'teaching'`): every slide
    // type has its own design, made for teaching in class. All strings arrive HTML-escaped.
    renderTeachingSlide(slide, idx, imageUrl, imageAlt) {
        const type = slide.type || 'academic';
        const list = (v) => (Array.isArray(v) ? v : []);
        const GREEN = '#064E3B';
        const GOLD = '#D4AF37';
        const figure = (maxH = 220) => (imageUrl ? `
            <figure data-pen="image" data-pen-style="circle" class="m-0 d-flex flex-column align-items-center justify-content-center rounded-4 p-2" style="background:#F3F8F5;border:1px solid #CFE3D8;">
                <img src="${imageUrl}" alt="${imageAlt}" title="${slide.image_credit ? `Image: ${slide.image_credit}` : imageAlt}" class="img-fluid rounded-3" style="max-height:${maxH}px;object-fit:contain;">
                <figcaption class="small text-muted mt-1 text-center">${imageAlt}</figcaption>
            </figure>` : '');
        const card = (icon, label, text, bg, accent, fill = false, pen = '') => (text ? `
            <div ${pen ? `data-pen="${pen}"` : ''} class="rounded-3 py-2 px-3${fill ? ' h-100' : ''}" style="background:${bg};border-left:4px solid ${accent};">
                <div class="fw-bold small mb-1 text-uppercase" style="color:${accent};letter-spacing:.4px;font-size:.72rem;"><i class="bi ${icon} me-1"></i>${label}</div>
                <div class="text-dark" style="line-height:1.45;font-size:.8rem;">${text}</div>
            </div>` : '');
        const header = `
            <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="badge rounded-pill px-3 py-2 fw-bold" style="background:${GREEN};color:${GOLD};letter-spacing:.5px;">${slide.badge || ''}</span>
                <span class="badge rounded-pill bg-light text-secondary border">${idx + 1} / ${this.totalSlides}</span>
            </div>
            <h3 class="fw-bold mb-3 align-self-start" data-pen="title" style="color:${GREEN};line-height:1.25;">${slide.title || ''}</h3>`;
        const footer = `
            <div class="d-flex justify-content-between align-items-center pt-2 mt-2 border-top small text-muted">
                <span><i class="bi bi-mortarboard-fill me-1" style="color:${GOLD};"></i>ALVIX • Day ${this.dayNum}</span>
                <span class="text-truncate ms-3" style="max-width:60%;">${this.lessonTitle}</span>
            </div>`;
        const page = (body) => `
            <div class="h-100 d-flex flex-column slide-fade-in rounded-4 p-3" style="background:#fff;color:#0F172A;">
                ${header}
                <div class="flex-grow-1" data-pen-scroll style="min-height:0;overflow-y:auto;overflow-x:hidden;">${body}</div>
                ${footer}
            </div>`;
        const withPicture = (left, maxH) => (imageUrl
            ? `<div class="row g-3 align-items-start"><div class="col-lg-7">${left}</div><div class="col-lg-5">${figure(maxH)}</div></div>`
            : left);
        const numbered = (items, accent = GREEN, pen = 'item') => list(items).map((p, i) => `
            <div class="d-flex align-items-start gap-2 mb-2" data-pen="${pen}-${i}">
                <span class="d-inline-flex align-items-center justify-content-center rounded-circle fw-bold flex-shrink-0" style="width:26px;height:26px;background:${accent};color:#fff;font-size:.75rem;">${i + 1}</span>
                <div class="small text-dark pt-1" style="line-height:1.45;">${p}</div>
            </div>`).join('');
        const checks = (items, pen = 'check') => list(items).map((p, i) => `
            <div class="d-flex align-items-start gap-2 mb-2 p-2 rounded-3" data-pen="${pen}-${i}" style="background:#F3F8F5;">
                <i class="bi bi-check-circle-fill" style="color:${GREEN};"></i><div class="small text-dark">${p}</div>
            </div>`).join('');

        if (type === 'cover') {
            const chips = list(slide.key_points).map((p, i) => `
                <span data-pen="chip-${i}" class="rounded-pill px-3 py-1 small" style="background:rgba(212,175,55,.15);border:1px solid rgba(212,175,55,.5);color:#FEF9E7;"><i class="bi bi-check2-circle me-1" style="color:${GOLD};"></i>${p}</span>`).join('');
            return `
                <div class="h-100 rounded-4 overflow-hidden d-flex slide-fade-in" style="background:linear-gradient(135deg,${GREEN} 0%,#022C22 100%);border:3px solid ${GOLD};">
                    <div class="p-4 p-md-5 d-flex flex-column justify-content-center flex-grow-1 text-white" style="min-width:0;">
                        <span class="badge align-self-start px-3 py-2 fw-bold" style="background:${GOLD};color:${GREEN};">${slide.badge || ''}</span>
                        <h1 class="display-6 fw-bold mt-3 mb-2 align-self-start" data-pen="title" style="text-shadow:0 2px 10px rgba(0,0,0,.35);">${slide.title || this.lessonTitle}</h1>
                        <div class="fw-semibold mb-1" style="color:#FEF9E7;"><i class="bi bi-journal-bookmark-fill me-1" style="color:${GOLD};"></i>${slide.course_name || this.courseTitle}</div>
                        <div class="small text-white-50 mb-3 align-self-start" data-pen="subtitle">${slide.subtitle || ''}</div>
                        <div class="small fw-bold text-uppercase mb-2" style="color:${GOLD};letter-spacing:.5px;">Today we learn</div>
                        <div class="d-flex flex-wrap gap-2">${chips}</div>
                    </div>
                    ${imageUrl ? `
                    <div class="d-none d-md-flex flex-shrink-0 position-relative overflow-hidden align-items-center justify-content-center" style="width:42%;border-left:3px solid ${GOLD};background:#022C22;">
                        <div aria-hidden="true" style="position:absolute;inset:-20px;background:url('${imageUrl}') center/cover no-repeat;filter:blur(18px) brightness(.55);"></div>
                        <img src="${imageUrl}" alt="${imageAlt}" data-pen="image" data-pen-style="circle" class="position-relative rounded-3 shadow" style="max-width:92%;max-height:88%;object-fit:contain;">
                    </div>` : ''}
                </div>`;
        }

        if (type === 'overview') {
            const objectives = list(slide.learning_objectives).map((p, i) => `
                <div class="col-sm-6"><div data-pen="obj-${i}" class="h-100 p-2 rounded-3 border d-flex gap-2 align-items-start bg-white shadow-sm">
                    <span class="fw-bold" style="color:${GOLD};font-size:1.1rem;">${String(i + 1).padStart(2, '0')}</span>
                    <span class="small text-dark">${p}</span>
                </div></div>`).join('');
            return page(withPicture(`
                <p class="small text-secondary mb-3" data-pen="briefing" style="line-height:1.6;">${slide.teacher_briefing || ''}</p>
                <div class="row g-2 mb-3">${objectives}</div>
                ${card('bi-stars', 'Rule of thumb', slide.teacher_core_rule, '#FEF9E7', '#B8860B', false, 'rule')}`, 200));
        }

        if (type === 'tools') {
            const priceStyle = { 'Free': 'background:#DCFCE7;color:#166534;', 'Free plan': 'background:#E0F2FE;color:#075985;', 'Paid': 'background:#FEF3C7;color:#92400E;' };
            const tools = list(slide.tools).map((tool, i) => `
                <div class="col-md-6"><div data-pen="tool-${i}" class="h-100 d-flex gap-3 align-items-start p-3 rounded-3 bg-white border shadow-sm">
                    <span class="d-inline-flex align-items-center justify-content-center rounded-3 flex-shrink-0" style="width:42px;height:42px;background:${i % 2 ? '#FEF9E7' : '#ECFDF5'};color:${i % 2 ? '#B8860B' : GREEN};font-size:1.3rem;"><i class="bi bi-tools"></i></span>
                    <div class="flex-grow-1" style="min-width:0;">
                        <div class="d-flex justify-content-between align-items-start gap-2">
                            <span class="fw-bold" style="color:${GREEN};">${tool.name || ''}</span>
                            <span class="badge rounded-pill flex-shrink-0" style="${priceStyle[tool.price] || 'background:#F1F5F9;color:#334155;'}">${tool.price || ''}</span>
                        </div>
                        <div class="small text-dark mt-1" style="line-height:1.4;">${tool.use || ''}</div>
                    </div>
                </div></div>`).join('');
            return page(withPicture(`<div class="row g-2">${tools}</div>`, 220));
        }

        if (list(slide.explained_points).length) {
            const items = list(slide.explained_points).map((item, i) => `
                <div data-pen="kp-${i}" class="d-flex gap-3 align-items-start p-2 px-3 mb-2 rounded-3 bg-white border shadow-sm">
                    <span class="d-inline-flex align-items-center justify-content-center rounded-circle fw-bold flex-shrink-0" style="width:30px;height:30px;background:${GREEN};color:${GOLD};">${i + 1}</span>
                    <div style="min-width:0;">
                        <div class="fw-bold" style="color:${GREEN};">${item.point || ''}</div>
                        <div class="small text-dark" style="line-height:1.45;">${item.detail || ''}</div>
                    </div>
                </div>`).join('');
            return page(items);  // full width: every point with its explanation
        }

        if (type === 'academic' && slide.teaching) {
            const t = slide.teaching;
            const ideas = list(t.key_ideas);
            const ideasHtml = ideas.length ? `
                <div class="rounded-3 py-2 px-3" style="background:#ECFDF5;border-left:4px solid ${GREEN};">
                    <div class="fw-bold text-uppercase mb-1" style="color:${GREEN};letter-spacing:.4px;font-size:.72rem;"><i class="bi bi-journal-check me-1"></i>Key ideas</div>
                    ${ideas.map((idea, i) => `<div data-pen="idea-${i}" class="d-flex gap-2 align-items-start mb-1" style="font-size:.85rem;"><i class="bi bi-check2-circle" style="color:${GREEN};"></i><span class="text-dark">${idea}</span></div>`).join('')}
                </div>` : card('bi-graph-up-arrow', 'Why it matters', t.why_it_matters, '#ECFDF5', GREEN, false, 'why');
            return page(`
                <div class="row g-3">
                    <div class="col-lg-7 d-flex flex-column gap-2">
                        <p class="mb-1 text-dark" data-pen="explanation" style="line-height:1.45;font-size:.88rem;">${t.explanation || ''}</p>
                        ${ideasHtml}
                        ${card('bi-lightbulb-fill', 'Example', t.example, '#FEF9E7', '#B8860B', false, 'example')}
                    </div>
                    <div class="col-lg-5 d-flex flex-column gap-2">
                        ${imageUrl ? figure(140) : ''}
                        ${ideas.length ? card('bi-graph-up-arrow', 'Why it matters', t.why_it_matters, '#F8FAFC', '#475569', false, 'why') : card('bi-exclamation-triangle-fill', 'Watch out', slide.watch_out, '#FEF2F2', '#B91C1C', false, 'watch')}
                        ${t.takeaway ? `<div data-pen="takeaway" class="px-3 py-2 rounded-3 fw-semibold" style="background:${GREEN};color:#FEF9E7;font-size:.8rem;"><i class="bi bi-bookmark-star-fill me-2" style="color:${GOLD};"></i>Remember: ${t.takeaway}</div>` : ''}
                    </div>
                </div>`);
        }

        if (type === 'academic' && (list(slide.today_points).length || list(slide.other_points).length)) {
            const chip = (p, today, i) => `<span ${today ? `data-pen="today-${i}" data-pen-style="circle"` : ''} class="rounded-pill px-3 py-2 small fw-semibold" style="${today ? `background:${GREEN};color:#fff;` : 'background:#fff;color:#334155;border:1px dashed #94A3B8;'}">${today ? '<i class="bi bi-star-fill me-1" style="color:#D4AF37;"></i>' : ''}${p}</span>`;
            return page(withPicture(`
                <div class="small fw-bold text-uppercase mb-2" style="color:${GREEN};">Today's lesson</div>
                <div class="d-flex flex-wrap gap-2 mb-3">${list(slide.today_points).map((p, i) => chip(p, true, i)).join('')}</div>
                <div class="small fw-bold text-uppercase mb-2 text-secondary">Coming in the other lessons of this topic</div>
                <div class="d-flex flex-wrap gap-2" data-pen="others">${list(slide.other_points).map((p, i) => chip(p, false, i)).join('')}</div>`, 200));
        }

        if (list(slide.visual_steps).length) {
            const steps = list(slide.visual_steps);
            const chain = steps.map((s, i) => `
                <div data-pen="step-${i}" data-pen-style="circle" class="flex-fill text-center p-2 rounded-3 shadow-sm position-relative" style="min-width:110px;background:${i % 2 ? '#FEF9E7' : '#ECFDF5'};border:1px solid ${i % 2 ? GOLD : '#A7D7C5'};">
                    <div class="mx-auto mb-1 d-flex align-items-center justify-content-center rounded-circle fw-bold" style="width:34px;height:34px;background:${i % 2 ? GOLD : GREEN};color:${i % 2 ? GREEN : '#fff'};">${i + 1}</div>
                    <div class="small fw-semibold text-dark">${s}</div>
                </div>${i < steps.length - 1 ? `<i class="bi bi-arrow-right-short fs-3 align-self-center" style="color:${GOLD};"></i>` : ''}`).join('');
            return page(`
                <div class="d-flex flex-wrap flex-lg-nowrap align-items-stretch gap-1 mb-3">${chain}</div>
                ${card('bi-stars', 'Rule to remember', list(slide.key_invariants)[0], '#FEF9E7', '#B8860B', false, 'rule')}`);
        }

        if (type === 'case_study') {
            return page(withPicture(`
                <div class="row g-2">
                    <div class="col-sm-6">${card('bi-building', 'Situation', slide.company_context, '#F8FAFC', '#475569', true, 'case-context')}</div>
                    <div class="col-sm-6">${card('bi-exclamation-octagon-fill', 'Problem', slide.problem_statement, '#FEF2F2', '#B91C1C', true, 'case-problem')}</div>
                    <div class="col-sm-6">${card('bi-tools', 'What they did', slide.solution_architecture, '#ECFDF5', GREEN, true, 'case-solution')}</div>
                    <div class="col-sm-6">${card('bi-graph-up-arrow', 'Result', slide.key_metric_impact, '#FEF9E7', '#B8860B', true, 'case-result')}</div>
                </div>`, 230));
        }

        if (type === 'tips_and_pitfalls') {
            const col = (items, icon, color, bg, label, pen) => `
                <div class="h-100 rounded-3 p-3" style="background:${bg};">
                    <div class="fw-bold small text-uppercase mb-2" style="color:${color};"><i class="bi ${icon} me-1"></i>${label}</div>
                    ${list(items).map((p, i) => `<div data-pen="${pen}-${i}" class="d-flex gap-2 mb-2 small text-dark"><i class="bi ${icon}" style="color:${color};"></i><span>${p}</span></div>`).join('')}
                </div>`;
            return page(`
                <div class="row g-3">
                    <div class="col-md-6">${col(slide.common_mistakes, 'bi-x-circle-fill', '#B91C1C', '#FEF2F2', 'Common mistakes', 'mistake')}</div>
                    <div class="col-md-6">${col(slide.pro_tips, 'bi-check-circle-fill', GREEN, '#ECFDF5', 'Good habits', 'habit')}</div>
                </div>`);
        }

        if (type === 'code') {
            return page(`
                <div class="row g-3">
                    <div class="col-lg-8"><div class="rounded-3 overflow-hidden" style="background:#0F172A;border:1.5px solid ${GOLD};">
                        <div class="px-3 py-1 small font-monospace" style="background:rgba(0,0,0,.4);color:${GOLD};"><i class="bi bi-code-slash me-1"></i>${slide.code_title || 'example'}</div>
                        <pre data-pen="code" class="mb-0 p-3 font-monospace" style="color:#E2E8F0;font-size:.8rem;max-height:300px;overflow:auto;">${slide.code_snippet || ''}</pre>
                    </div></div>
                    <div class="col-lg-4">${card('bi-eye-fill', 'What to notice', list(slide.teacher_observations).join(' '), '#ECFDF5', GREEN, true, 'notice')}</div>
                </div>`);
        }

        if (type === 'assignment') {
            return page(`
                <div class="row g-3">
                    <div class="col-lg-7">
                        <div class="small fw-bold text-uppercase mb-2" style="color:${GREEN};"><i class="bi bi-pencil-square me-1"></i>Tasks</div>
                        ${numbered(slide.assignment_tasks, GREEN, 'task')}
                    </div>
                    <div class="col-lg-5">
                        <div class="small fw-bold text-uppercase mb-2" style="color:${GREEN};"><i class="bi bi-clipboard-check me-1"></i>Before you submit</div>
                        <div data-pen="checks">${checks(slide.success_checklist, 'submit')}</div>
                        ${slide.next_day_preview ? `<div data-pen="next" class="small mt-2 p-2 rounded-3" style="background:#FEF9E7;"><i class="bi bi-arrow-right-circle-fill me-1" style="color:${GOLD};"></i>${slide.next_day_preview}</div>` : ''}
                    </div>
                </div>`);
        }

        if (type === 'quiz') {
            const letters = ['A', 'B', 'C', 'D', 'E'];
            const qs = list(slide.questions).map((q, i) => {
                const options = list(q.options);
                const correct = Number.isInteger(q.correct_answer) ? q.correct_answer : options.indexOf(q.correct);
                return `
                <div data-pen="q-${i}" class="p-2 px-3 mb-2 rounded-3 border bg-white shadow-sm">
                    <div class="fw-semibold small mb-2" style="color:${GREEN};">Q${i + 1}. ${q.question || ''}</div>
                    <div class="row g-1 mb-1">${options.map((o, j) => `<div class="col-sm-6"><div class="small p-1 px-2 rounded-2" style="background:#F8FAFC;"><b style="color:${GOLD};">${letters[j] || j + 1}.</b> ${o}</div></div>`).join('')}</div>
                    <details class="small"><summary class="fw-semibold" style="color:#1D4ED8;cursor:pointer;">Show answer</summary>
                        <div class="mt-1 p-2 rounded-2" style="background:#ECFDF5;"><b>${correct >= 0 ? `${letters[correct] || ''}. ${options[correct] || ''}` : (q.correct || '')}</b>${q.explanation ? ` — ${q.explanation}` : ''}</div>
                    </details>
                </div>`;
            }).join('');
            return page(qs);
        }

        if (type === 'verification') {
            return page(withPicture(`
                <div class="small fw-bold text-uppercase mb-2" style="color:${GREEN};">By now you can</div>
                ${checks(slide.checklist)}
                ${slide.next_milestone ? `<div data-pen="next" class="mt-3 p-2 px-3 rounded-3 fw-semibold small" style="background:${GREEN};color:#FEF9E7;"><i class="bi bi-signpost-2-fill me-1" style="color:${GOLD};"></i>${slide.next_milestone}</div>` : ''}`, 200));
        }

        return page(withPicture(numbered(slide.key_points), 220));
    }

    // ------------------------------------------------------------------
    // Whiteboard pen: while Inara speaks, a pen underlines or circles the part of the slide she
    // is talking about, like a teacher at a whiteboard. Each slide's `narration_segments` (from
    // the backend) says which element (`data-pen`) each part of the narration is about; the
    // spoken position (audio time, speech word boundary, or the muted timer) picks the part.
    // ------------------------------------------------------------------
    penSetup(slide) {
        this.penSegments = Array.isArray(slide && slide.narration_segments) ? slide.narration_segments : [];
        this.penIdx = -1;
        this.penPrevRect = null;
        let pos = 0;
        this.penStarts = this.penSegments.map((s) => {
            const start = pos;
            pos += String(s.text || '').length + 1;
            return start;
        });
        this.penTotal = Math.max(1, pos);
        const vp = this.slideViewport;
        if (!vp || !this.penSegments.length) {
            this.penLayer = null;
            return;
        }
        if (!document.getElementById('inaraPenStyle')) {
            const style = document.createElement('style');
            style.id = 'inaraPenStyle';
            style.textContent = `
                .pen-focus { background-color: rgba(250, 204, 21, 0.22) !important; border-radius: 6px; transition: background-color .35s ease; }
                .pen-stroke { transition: stroke-dashoffset .9s ease-out, opacity .6s ease; }
                .pen-cursor { position: absolute; left: 0; top: 0; z-index: 6; pointer-events: none; font-size: 1.7rem; color: #B91C1C;
                    transition: transform .9s ease-out, opacity .3s ease; opacity: 0; filter: drop-shadow(0 2px 2px rgba(0,0,0,.25)); }`;
            document.head.appendChild(style);
        }
        const NS = 'http://www.w3.org/2000/svg';
        const layer = document.createElementNS(NS, 'svg');
        layer.setAttribute('class', 'pen-layer');
        layer.setAttribute('aria-hidden', 'true');
        layer.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:5;overflow:visible;';
        const defs = document.createElementNS(NS, 'defs');
        defs.innerHTML = '<marker id="penArrowHead" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="#B91C1C"/></marker>';
        layer.appendChild(defs);
        vp.appendChild(layer);
        const cursor = document.createElement('div');
        cursor.className = 'pen-cursor';
        cursor.innerHTML = '<i class="bi bi-pencil-fill"></i>';
        vp.appendChild(cursor);
        this.penLayer = layer;
        this.penCursor = cursor;
    }

    penAtFraction(fraction) {
        if (!this.penSegments || !this.penSegments.length) return;
        this.penAtChar(Math.max(0, Math.min(1, fraction)) * this.penTotal);
    }

    penAtChar(charIndex) {
        if (!this.penSegments || !this.penSegments.length) return;
        let i = 0;
        while (i + 1 < this.penStarts.length && this.penStarts[i + 1] <= charIndex) i += 1;
        this.penGo(i);
    }

    penGo(i) {
        if (i === this.penIdx || !this.penLayer || i < 0 || i >= this.penSegments.length) return;
        this.penIdx = i;
        const vp = this.slideViewport;
        const target = String(this.penSegments[i].target || '');
        if (!/^[a-z0-9-]+$/.test(target)) return;
        this.penLayer.querySelectorAll('.pen-stroke').forEach((p) => { p.style.opacity = '0.3'; });
        vp.querySelectorAll('.pen-focus').forEach((e) => e.classList.remove('pen-focus'));
        const el = vp.querySelector(`[data-pen="${target}"]`);
        if (!el) return;

        // Bring the element into view inside the slide's own scroll area (never scroll the page).
        const scroller = el.closest('[data-pen-scroll]');
        if (scroller) {
            const er = el.getBoundingClientRect();
            const sr = scroller.getBoundingClientRect();
            if (er.bottom > sr.bottom || er.top < sr.top) {
                scroller.scrollTop += (er.top - sr.top) - 8;
            }
        }
        el.classList.add('pen-focus');

        // A picture that is still loading has no size yet: circle it once it has loaded.
        const img = el.tagName === 'IMG' ? el : el.querySelector('img');
        if (img && !img.complete) {
            img.addEventListener('load', () => { if (this.penIdx === i) this.penDraw(i, el, target); }, { once: true });
            return;
        }
        this.penDraw(i, el, target);
    }

    penDraw(i, el, target) {
        if (!this.penLayer || !el.isConnected) return;
        const vp = this.slideViewport;
        const vr = vp.getBoundingClientRect();
        const r = el.getBoundingClientRect();
        const box = { x: r.left - vr.left, y: r.top - vr.top, w: r.width, h: r.height };
        const style = el.getAttribute('data-pen-style') || 'underline';
        const NS = 'http://www.w3.org/2000/svg';
        const strokes = [];
        let endX;
        let endY;
        if (style === 'circle') {
            const cx = box.x + box.w / 2;
            const cy = box.y + box.h / 2;
            // Stay inside the slide: a full-height picture gets a loop just inside its edges.
            const rx = Math.max(12, Math.min(box.w / 2 + 8, cx - 3, vr.width - cx - 3));
            const ry = Math.max(12, Math.min(box.h / 2 + 7, cy - 3, vr.height - cy - 3));
            // A hand-drawn loop: a slightly wobbly ellipse that overshoots its start, like a pen.
            const pts = [];
            for (let a = 0; a <= 400; a += 12) {
                const t = (a * Math.PI) / 180;
                const wobble = 1 + 0.035 * Math.sin(3 * t + 1) + (a > 360 ? 0.05 : 0);
                pts.push(`${(cx + rx * wobble * Math.cos(t + 3.4)).toFixed(1)} ${(cy + ry * wobble * Math.sin(t + 3.4)).toFixed(1)}`);
            }
            strokes.push(`M ${pts[0]} L ${pts.slice(1).join(' L ')}`);
            endX = cx + rx * 0.7;
            endY = cy - ry * 0.7;
        } else {
            const y = box.y + box.h + 3;
            const x0 = box.x + 2;
            const w = Math.max(30, box.w - 6);
            strokes.push(`M ${x0} ${y} Q ${x0 + w * 0.25} ${y + 3} ${x0 + w * 0.5} ${y} T ${x0 + w} ${y + 1}`);
            endX = x0 + w;
            endY = y;
        }
        // Arrow from the previous step to this one (workflow chains).
        if (this.penPrevRect && /^step-/.test(target) && /^step-/.test(String((this.penSegments[i - 1] || {}).target || ''))) {
            const p = this.penPrevRect;
            // Below the steps, so the arrow never crosses the slide title.
            const sx = p.x + p.w / 2;
            const sy = p.y + p.h + 9;
            const ex = box.x + box.w / 2;
            const ey = box.y + box.h + 9;
            strokes.push(`M ${sx} ${sy} Q ${(sx + ex) / 2} ${Math.max(sy, ey) + 26} ${ex} ${ey}`);
        }
        strokes.forEach((d, k) => {
            const path = document.createElementNS(NS, 'path');
            path.setAttribute('d', d);
            path.setAttribute('class', 'pen-stroke');
            path.setAttribute('fill', 'none');
            path.setAttribute('stroke', '#B91C1C');
            path.setAttribute('stroke-width', style === 'circle' ? '2.6' : '3');
            path.setAttribute('stroke-linecap', 'round');
            if (k > 0) path.setAttribute('marker-end', 'url(#penArrowHead)');
            this.penLayer.appendChild(path);
            const len = path.getTotalLength ? path.getTotalLength() : 600;
            path.style.strokeDasharray = `${len}`;
            path.style.strokeDashoffset = `${len}`;
            requestAnimationFrame(() => requestAnimationFrame(() => { path.style.strokeDashoffset = '0'; }));
        });
        if (this.penCursor) {
            this.penCursor.style.opacity = '1';
            this.penCursor.style.transform = `translate(${endX - 4}px, ${endY - 30}px)`;
        }
        this.penPrevRect = box;
    }

    playWithWebSpeech(narration) {
        if (this._destroyed) return;
        if (!('speechSynthesis' in window)) {
            const fallbackMs = (this.slideDurations[this.currentIdx] || 8) * 1000;
            clearTimeout(this.autoAdvanceTimeout);
            this.autoAdvanceTimeout = setTimeout(() => {
                if (this.isPlaying) this.onSlideFinished();
            }, fallbackMs);
            return;
        }

        const narrationId = ++this.narrationId;
        const isCurrent = () => !this._destroyed && narrationId === this.narrationId;

        try {
            window.speechSynthesis.cancel();
            if (window.speechSynthesis.paused) {
                window.speechSynthesis.resume();
            }
        } catch (e) {}

        const utterance = new SpeechSynthesisUtterance(narration);
        const voices = window.speechSynthesis.getVoices();

        const isFemale = (v) => {
            const n = (v.name || '').toLowerCase();
            if (['david', 'guy', 'george', 'mark', 'michael', 'paul', 'james'].some(m => n.includes(m))) return false;
            return ['female', 'jenny', 'aria', 'zira', 'samantha', 'victoria', 'karen', 'moira', 'natural', 'google us english'].some(h => n.includes(h));
        };

        const preferredVoice = voices.find(v => v.lang.startsWith('en') && isFemale(v)) ||
                               voices.find(v => v.lang.startsWith('en') && !['david', 'guy'].some(m => (v.name||'').toLowerCase().includes(m))) ||
                               voices.find(v => v.lang.startsWith('en')) ||
                               voices[0];

        if (preferredVoice) utterance.voice = preferredVoice;
        utterance.rate = this.playbackSpeed;
        utterance.pitch = 1.05;

        this.avatar.setSpeaking(true);
        if (this.soundWave) this.soundWave.classList.add('speaking');

        let mouthTimer = null;
        utterance.onboundary = (e) => {
            if (!isCurrent()) return;
            if (typeof e.charIndex === 'number') this.penAtChar(e.charIndex);
            if (e.name === 'word') {
                this.avatar.setFrame('mouth_open');
                clearTimeout(mouthTimer);
                mouthTimer = setTimeout(() => {
                    this.avatar.setFrame('idle');
                }, 130);
            } else if (e.name === 'sentence') {
                this.avatar.setHeadTilt(Math.random() > 0.5 ? 'left' : 'right');
            }
        };

        utterance.onend = () => {
            if (!isCurrent()) return;  // a jump cancelled this narration
            this.avatar.setSpeaking(false);
            if (this.soundWave) this.soundWave.classList.remove('speaking');
            if (this.isPlaying) {
                this.onSlideFinished();
            }
        };

        utterance.onerror = (err) => {
            if (!isCurrent()) return;  // "interrupted"/"canceled" after a jump: not a finished slide
            console.warn("SpeechSynthesis utterance error:", err);
            this.avatar.setSpeaking(false);
            if (this.soundWave) this.soundWave.classList.remove('speaking');
            if (this.isPlaying) {
                this.onSlideFinished();
            }
        };

        const estimatedMs = Math.max(8000, ((narration.split(/\s+/).length / 2.3) / this.playbackSpeed) * 1000 + 1500);
        clearTimeout(this.watchdogTimer);
        this.watchdogTimer = setTimeout(() => {
            if (isCurrent() && this.isPlaying && window.speechSynthesis.speaking) {
                window.speechSynthesis.cancel();
                this.onSlideFinished();
            }
        }, estimatedMs + 10000);

        try {
            window.speechSynthesis.speak(utterance);
        } catch (e) {
            console.warn("speechSynthesis speak failed, triggering fallback:", e);
            setTimeout(() => { if (isCurrent()) this.onSlideFinished(); }, 7000);
        }
    }

    playCurrentSlideAudio() {
        if (this._destroyed) return;
        clearTimeout(this.autoAdvanceTimeout);
        clearTimeout(this.watchdogTimer);
        clearInterval(this.mutedTickerTimer);

        if (!this.isPlaying) return;

        const slide = this.slidesList[this.currentIdx] || {};
        const narration = (slide.narration || `${this.lessonTitle}. Masterclass key concepts for slide ${this.currentIdx + 1}.`).trim();
        const audioUrl = slide.audio_url;

        if (this.captionText) {
            this.captionText.innerText = narration;
        }

        if (this.isMuted) {
            this.avatar.setSpeaking(false);
            if (this.soundWave) this.soundWave.classList.remove('speaking');
            if (this.playerStatus) {
                this.playerStatus.innerText = `Slide ${this.currentIdx + 1} of ${this.totalSlides} (Audio Muted)`;
            }

            const estimatedSec = Math.max(8.0, (narration.split(/\s+/).length / 2.3) / this.playbackSpeed);
            let elapsed = 0;
            this.mutedTickerTimer = setInterval(() => {
                if (!this.isPlaying || !this.isMuted) {
                    clearInterval(this.mutedTickerTimer);
                    return;
                }
                elapsed += 0.5;
                this.updateVideoProgress(elapsed);
                this.penAtFraction(elapsed / estimatedSec);
                if (elapsed >= estimatedSec) {
                    clearInterval(this.mutedTickerTimer);
                    this.onSlideFinished();
                }
            }, 500);
            return;
        }

        // Try pre-rendered audio URL first, then fallback to Web Speech
        if (audioUrl && audioUrl.length > 5) {
            this.lectureAudio.src = audioUrl;
            this.lectureAudio.playbackRate = this.playbackSpeed;
            this.lectureAudio.currentTime = 0;
            this.avatar.setSpeaking(true);
            if (this.soundWave) this.soundWave.classList.add('speaking');

            const audioNarrationId = ++this.narrationId;
            const playPromise = this.lectureAudio.play();
            if (playPromise !== undefined) {
                playPromise.then(() => {
                    if (audioNarrationId !== this.narrationId) return;
                    if (this.playerStatus) {
                        this.playerStatus.innerText = `${this.avatar.avatarName} Lecturing (Slide ${this.currentIdx + 1} of ${this.totalSlides})`;
                    }
                }).catch(err => {
                    // AbortError from a jump (play() interrupted by pause()) is not a failure.
                    if (audioNarrationId !== this.narrationId || this._destroyed) return;
                    console.warn("Audio element play error, falling back to Web Speech:", err);
                    this.playWithWebSpeech(narration);
                });
            }
        } else {
            this.playWithWebSpeech(narration);
            if (this.playerStatus) {
                this.playerStatus.innerText = `${this.avatar.avatarName} Lecturing (Slide ${this.currentIdx + 1} of ${this.totalSlides})`;
            }

            let startMs = Date.now();
            const durationSec = Math.max(8.0, (narration.split(/\s+/).length / 2.3) / this.playbackSpeed);
            clearInterval(this.mutedTickerTimer);
            this.mutedTickerTimer = setInterval(() => {
                if (!this.isPlaying) {
                    clearInterval(this.mutedTickerTimer);
                    return;
                }
                const sec = (Date.now() - startMs) / 1000;
                this.updateVideoProgress(Math.min(sec, durationSec));
                if (sec >= durationSec) {
                    clearInterval(this.mutedTickerTimer);
                }
            }, 300);
        }
    }

    onSlideFinished() {
        if (this._destroyed) return;
        this.completedSlides.add(this.currentIdx);
        this.canAdvance = true;
        this.updateSlideNavigationState();

        if (this.currentIdx + 1 >= this.totalSlides) {
            this.isPlaying = false;
            this.updatePlayIcon();
            this.avatar.setSpeaking(false);
            this.avatar.setFrame('idle');
            this.updateVideoProgress(this.slideDurations[this.totalSlides - 1] || 7.5);
            if (this.completionOverlay) {
                this.completionOverlay.classList.remove('d-none');
                this.completionOverlay.classList.add('d-flex');
            }
            if (this.playerStatus) {
                this.playerStatus.innerText = "Lecture Finished • Congratulations!";
            }
        } else {
            // Auto advance smoothly to the next slide!
            this.goToSlide(this.currentIdx + 1, true);
        }
    }

    updateVideoProgress(currentSlideSec) {
        let elapsedBefore = 0;
        for (let i = 0; i < this.currentIdx; i++) {
            elapsedBefore += this.slideDurations[i] || 8.0;
        }
        const totalElapsed = elapsedBefore + currentSlideSec;
        const totalDuration = this.totalDurationSeconds;

        const formatMinSec = (s) => {
            const m = Math.floor(s / 60);
            const sec = Math.floor(s % 60);
            return `${m}:${sec < 10 ? '0' : ''}${sec}`;
        };

        if (this.videoTimeCounter) {
            this.videoTimeCounter.innerText = `${formatMinSec(totalElapsed)} / ${formatMinSec(totalDuration)}`;
        }
    }

    updatePlayIcon() {
        if (!this.mainPlayIcon) return;
        if (this.isPlaying) {
            this.mainPlayIcon.className = "bi bi-pause-fill";
            if (this.mainPlayPauseBtn) this.mainPlayPauseBtn.title = "Pause Lesson";
        } else {
            this.mainPlayIcon.className = "bi bi-play-fill";
            if (this.mainPlayPauseBtn) this.mainPlayPauseBtn.title = "Play Lesson";
        }
    }

    goToSlide(targetIdx, keepPlaying) {
        if (targetIdx < 0) targetIdx = 0;
        if (targetIdx >= this.totalSlides) targetIdx = this.totalSlides - 1;

        // Immediately cancel previous slide audio & speech synthesis (and ignore its late events)
        this.narrationId++;
        if (this.lectureAudio && !this.lectureAudio.paused) {
            this.lectureAudio.pause();
        }
        if ('speechSynthesis' in window) {
            try { window.speechSynthesis.cancel(); } catch (e) {}
        }
        clearTimeout(this.autoAdvanceTimeout);
        clearTimeout(this.watchdogTimer);
        clearInterval(this.mutedTickerTimer);

        // Jump to target slide
        this.currentIdx = targetIdx;
        this.completedSlides.add(targetIdx);
        this.renderSlide(this.currentIdx);
        this.updateSlideNavigationState();
        this.updateVideoProgress(0);

        // Synchronize explanation drawer with the jumped slide
        if (typeof window.updateExplanationContent === 'function') {
            window.updateExplanationContent(this.currentIdx);
        }

        if (this.isPlaying || keepPlaying) {
            this.isPlaying = true;
            this.updatePlayIcon();
            this.playCurrentSlideAudio();
        } else {
            if (this.playerStatus) {
                this.playerStatus.innerText = `Slide ${this.currentIdx + 1} of ${this.totalSlides} (Jumped)`;
            }
            if (this.soundWave) this.soundWave.classList.remove('speaking');
        }
    }

    startPlayback() {
        if (this.playOverlay) {
            this.playOverlay.style.opacity = "0";
            setTimeout(() => { this.playOverlay.style.display = "none"; }, 250);
        }
        if (this.completionOverlay) {
            this.completionOverlay.classList.add('d-none');
            this.completionOverlay.classList.remove('d-flex');
        }

        this.isPlaying = true;
        this.avatar.resume();
        this.updatePlayIcon();
        this.playTransitionChime();

        if (this.currentIdx >= this.totalSlides - 1 && this.completedSlides.has(this.currentIdx)) {
            this.goToSlide(0, true);
        } else {
            this.goToSlide(this.currentIdx, true);
        }
    }

    togglePlay() {
        if (this.isPlaying) {
            // Synchronized Pause: Voice, Avatar Animation, and Telemetry pause together!
            this.isPlaying = false;
            this.updatePlayIcon();
            this.avatar.pause();

            if (this.soundWave) this.soundWave.classList.remove('speaking');
            if (this.playerStatus) this.playerStatus.innerText = "Paused";

            if (this.lectureAudio && !this.lectureAudio.paused) {
                this.lectureAudio.pause();
            }
            if ('speechSynthesis' in window) {
                try { window.speechSynthesis.pause(); } catch (e) {}
            }
            clearTimeout(this.autoAdvanceTimeout);
            clearTimeout(this.watchdogTimer);
            clearInterval(this.mutedTickerTimer);
        } else {
            // Synchronized Resume
            this.isPlaying = true;
            this.updatePlayIcon();
            this.avatar.resume();

            if (this.lectureAudio && this.lectureAudio.src && this.lectureAudio.paused && this.lectureAudio.currentTime > 0) {
                this.lectureAudio.play();
                this.avatar.setSpeaking(true);
                if (this.soundWave) this.soundWave.classList.add('speaking');
            } else if ('speechSynthesis' in window && window.speechSynthesis.paused) {
                window.speechSynthesis.resume();
                this.avatar.setSpeaking(true);
                if (this.soundWave) this.soundWave.classList.add('speaking');
            } else {
                this.goToSlide(this.currentIdx, true);
            }
        }
    }

    buildSlideDots() {
        const dotsContainer = document.getElementById('slideDotsContainer');
        if (!dotsContainer) return;

        dotsContainer.innerHTML = '';
        for (let i = 0; i < this.totalSlides; i++) {
            const dot = document.createElement('button');
            dot.className = `slide-dot ${i === 0 ? 'active' : ''}`;
            dot.dataset.slide = i;
            dot.title = `Jump to Slide ${i + 1}`;
            dot.innerText = i + 1;
            dot.style.cursor = 'pointer';
            dot.onclick = (e) => {
                e.stopPropagation();
                if (this.playOverlay) this.playOverlay.style.display = "none";
                this.goToSlide(i, this.isPlaying);
            };
            dotsContainer.appendChild(dot);
        }
    }

    bindEvents() {
        if (this.mainPlayPauseBtn) {
            this._listen(this.mainPlayPauseBtn, 'click', (e) => {
                e.preventDefault();
                this.togglePlay();
            });
        }

        if (this.playOverlay) {
            this._listen(this.playOverlay, 'click', (e) => {
                e.preventDefault();
                this.startPlayback();
            });
        }

        if (this.replaySlideBtn) {
            this._listen(this.replaySlideBtn, 'click', (e) => {
                e.preventDefault();
                this.goToSlide(this.currentIdx, true);
            });
        }

        if (this.replayFullBtn) {
            this._listen(this.replayFullBtn, 'click', (e) => {
                e.preventDefault();
                if (this.completionOverlay) {
                    this.completionOverlay.classList.add('d-none');
                    this.completionOverlay.classList.remove('d-flex');
                }
                this.goToSlide(0, true);
            });
        }

        if (this.prevSlideBtn) {
            this._listen(this.prevSlideBtn, 'click', (e) => {
                e.preventDefault();
                if (this.currentIdx > 0) {
                    this.goToSlide(this.currentIdx - 1, this.isPlaying);
                }
            });
        }

        if (this.nextSlideBtn) {
            this._listen(this.nextSlideBtn, 'click', (e) => {
                e.preventDefault();
                if (this.currentIdx < this.totalSlides - 1) {
                    this.goToSlide(this.currentIdx + 1, this.isPlaying);
                }
            });
        }

        // Speed controls
        document.querySelectorAll('.speed-option').forEach(item => {
            this._listen(item, 'click', (e) => {
                e.preventDefault();
                const speed = parseFloat(item.dataset.speed || 1.0);
                this.playbackSpeed = speed;
                if (this.speedLabel) this.speedLabel.innerText = `${speed}x`;
                if (this.lectureAudio) this.lectureAudio.playbackRate = speed;
                if (this.isPlaying) this.goToSlide(this.currentIdx, true);
            });
        });

        // Mute toggle
        if (this.muteToggleBtn) {
            this._listen(this.muteToggleBtn, 'click', () => {
                this.isMuted = !this.isMuted;
                if (this.isMuted) {
                    if (this.muteIcon) this.muteIcon.className = "bi bi-volume-mute-fill text-danger";
                    this.lectureAudio.muted = true;
                    this.narrationId++;  // the cancelled speech must not count as a finished slide
                    if ('speechSynthesis' in window) {
                        try { window.speechSynthesis.cancel(); } catch (e) {}
                    }
                    this.avatar.setSpeaking(false);
                    if (this.soundWave) this.soundWave.classList.remove('speaking');
                    if (this.playerStatus) {
                        this.playerStatus.innerText = `Slide ${this.currentIdx + 1} of ${this.totalSlides} (Muted)`;
                    }
                    // Keep the lecture moving silently (muted timer) on the same slide.
                    if (this.isPlaying) this.goToSlide(this.currentIdx, true);
                } else {
                    if (this.muteIcon) this.muteIcon.className = "bi bi-volume-up-fill";
                    this.lectureAudio.muted = false;
                    if (this.playerStatus) {
                        this.playerStatus.innerText = this.isPlaying ? `${this.avatar.avatarName} Lecturing (Slide ${this.currentIdx + 1} of ${this.totalSlides})` : "Audio Enabled";
                    }
                    if (this.isPlaying) this.goToSlide(this.currentIdx, true);
                }
            });
        }

        if (this.captionsToggleBtn && this.captionBar) {
            this._listen(this.captionsToggleBtn, 'click', () => {
                this.captionBar.classList.toggle('d-none');
                const isVisible = !this.captionBar.classList.contains('d-none');
                this.captionsToggleBtn.classList.toggle('btn-golden', isVisible);
                this.captionsToggleBtn.classList.toggle('btn-outline-secondary', !isVisible);
            });
        }

        this._listen(document, 'keydown', (e) => {
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
            if (e.code === 'Space') {
                e.preventDefault();
                this.togglePlay();
            } else if (e.code === 'ArrowRight') {
                e.preventDefault();
                if (this.currentIdx < this.totalSlides - 1) {
                    this.goToSlide(this.currentIdx + 1, this.isPlaying);
                }
            } else if (e.code === 'ArrowLeft') {
                e.preventDefault();
                if (this.currentIdx > 0) {
                    this.goToSlide(this.currentIdx - 1, this.isPlaying);
                }
            }
        });
    }

    setupWatchTimeTracker() {
        this.watchTimeInterval = setInterval(() => {
            const isTabVisible = document.visibilityState === 'visible' && !document.hidden;
            const isVoiceSpeaking = this.isPlaying && !this.isMuted && (
                (this.lectureAudio && !this.lectureAudio.paused && !this.lectureAudio.ended) ||
                (window.speechSynthesis && window.speechSynthesis.speaking && !window.speechSynthesis.paused) ||
                this.avatar.isSpeaking
            );

            // Verified counting: only when the tab is visible and narration is actively playing
            if (isTabVisible && isVoiceSpeaking) {
                this.accumulatedWatchSec += 1;

                if (this.accumulatedWatchSec >= 5 && this.watchTimeUrl) {
                    const sendSec = this.accumulatedWatchSec;
                    this.accumulatedWatchSec = 0;

                    fetch(this.watchTimeUrl, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                            "X-CSRFToken": this.csrfToken
                        },
                        body: JSON.stringify({ seconds: sendSec })
                    })
                    .then(r => r.json())
                    .then(data => {
                        if (data && data.status === 'ok') {
                            const badge = document.getElementById('lessonWatchTimeBadge');
                            if (badge) {
                                const m = Math.floor(data.watch_time_seconds / 60);
                                const s = data.watch_time_seconds % 60;
                                const reqM = Math.floor(data.required_watch_seconds / 60);
                                badge.innerHTML = `<i class="bi bi-stopwatch me-1"></i> Watch Time: ${m}m ${s}s / ${reqM}m (${data.percentage}%)`;
                                if (data.is_completed) {
                                    badge.classList.remove('bg-secondary');
                                    badge.classList.add('bg-success');
                                }
                            }
                        }
                    })
                    .catch(err => console.debug("Watch-time telemetry heartbeat:", err));
                }
            }
        }, 1000);
    }

    // Teardown for single-page apps (React unmount): stops audio, speech, timers and listeners.
    destroy() {
        this._destroyed = true;
        this.isPlaying = false;
        clearTimeout(this.autoAdvanceTimeout);
        clearTimeout(this.watchdogTimer);
        clearInterval(this.mutedTickerTimer);
        clearInterval(this.watchTimeInterval);
        cancelAnimationFrame(this.rafId);
        this._listeners.forEach(([target, type, handler, options]) => {
            target.removeEventListener(type, handler, options);
        });
        this._listeners = [];
        try {
            this.lectureAudio.pause();
            this.lectureAudio.removeAttribute('src');
            this.lectureAudio.load();
        } catch (e) {}
        if ('speechSynthesis' in window) {
            try { window.speechSynthesis.cancel(); } catch (e) {}
        }
        if (this.audioCtx) {
            try { this.audioCtx.close(); } catch (e) {}
            this.audioCtx = null;
        }
    }
}

// Export classes to global window
window.AvatarPlayer = AvatarPlayer;
window.IntroSequence = IntroSequence;
window.LecturePlayer = LecturePlayer;
