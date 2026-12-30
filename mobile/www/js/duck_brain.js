/**
 * Offline dual-mode dialogue engine and time-period care scheduler.
 * Pure vanilla ES module matching code/duck_brain.py behavior.
 */

function pickRandom(items, rng) {
  if (!Array.isArray(items) || items.length === 0) {
    return "";
  }
  const idx = Math.min(items.length - 1, Math.max(0, Math.floor(rng() * items.length)));
  return items[idx];
}

export class DialogueEngine {
  constructor(corpus, rng = Math.random) {
    this.corpus = corpus;
    this.rng = rng;
    this.debugStep = 0;
  }

  startDebug() {
    this.debugStep = 0;
    return this.corpus.debug_steps[0];
  }

  celebrateAha() {
    this.debugStep = 0;
    return pickRandom(this.corpus.aha_celebrations, this.rng);
  }

  petResponse() {
    return pickRandom(this.corpus.pet_responses, this.rng);
  }

  replyChat(userText) {
    const text = String(userText ?? "").trim().toLowerCase();
    if (!text) {
      return "想到什么就随便打几个字发给我吧，我一直都在听~";
    }
    for (const intent of this.corpus.chat_intents) {
      if (intent.keywords.some((w) => text.includes(w.toLowerCase()))) {
        return pickRandom(intent.replies, this.rng);
      }
    }
    return pickRandom(this.corpus.fallback_replies, this.rng);
  }

  replyDebug(userText) {
    const text = String(userText ?? "").trim().toLowerCase();
    if (!text) {
      return "别急，想到什么就打几个字发给我，我们一步一步慢慢理~";
    }
    let prefix = "";
    if (this.corpus.stuck_keywords.some((w) => text.includes(w.toLowerCase()))) {
      prefix = `${pickRandom(this.corpus.empathy_prefixes, this.rng)}\n`;
    }
    if (this.debugStep < 4) {
      this.debugStep += 1;
      return prefix + this.corpus.debug_steps[this.debugStep];
    }
    return prefix + pickRandom(this.corpus.debug_loop, this.rng);
  }
}

export class LifeScheduler {
  constructor(corpus, restMinutes = 45, rng = Math.random) {
    this.corpus = corpus;
    this.restMinutes = restMinutes;
    this.rng = rng;
    this.lastRestTime = Date.now();
  }

  getPeriod(date = new Date()) {
    const h = date.getHours();
    if (h >= 6 && h <= 10) {
      return "morning";
    }
    if (h >= 11 && h <= 13) {
      return "noon";
    }
    if (h >= 14 && h <= 17) {
      return "afternoon";
    }
    if (h >= 18 && h <= 22) {
      return "evening";
    }
    return "late_night";
  }

  pickTopic({ now = new Date(), dnd = false, force = false } = {}) {
    if (dnd && !force) {
      return null;
    }
    const current = now instanceof Date ? now : new Date(now);
    const currentMs = current.getTime();
    if (currentMs - this.lastRestTime >= this.restMinutes * 60_000) {
      this.lastRestTime = currentMs;
      return pickRandom(this.corpus.rest_care, this.rng);
    }
    const period = this.getPeriod(current);
    return pickRandom(this.corpus.period_topics[period], this.rng);
  }
}
