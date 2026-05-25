// EventManager — owns the events array, handles CRUD and persistence

class EventManager {
  constructor() {
    this.events = [];
  }

  setEvents(events) {
    this.events = events;
  }

  getAll() {
    return [...this.events];
  }

  getByDate(dateStr) {
    return this.events
      .filter(e => e.date === dateStr)
      .sort((a, b) => {
        if (!a.time && !b.time) return 0;
        if (!a.time) return -1;
        if (!b.time) return 1;
        return a.time.localeCompare(b.time);
      });
  }

  getById(id) {
    return this.events.find(e => e.id === id) || null;
  }

  async add(eventData) {
    const event = {
      id: this._generateId(),
      title: eventData.title,
      date: eventData.date,
      time: eventData.time || null,
      description: eventData.description || '',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    this.events.push(event);
    await storage.saveEvents(this.events);
    return event;
  }

  async update(id, eventData) {
    const idx = this.events.findIndex(e => e.id === id);
    if (idx === -1) return null;
    this.events[idx] = {
      ...this.events[idx],
      title: eventData.title,
      date: eventData.date,
      time: eventData.time || null,
      description: eventData.description || '',
      updatedAt: new Date().toISOString(),
    };
    await storage.saveEvents(this.events);
    return this.events[idx];
  }

  async delete(id) {
    const idx = this.events.findIndex(e => e.id === id);
    if (idx === -1) return;
    this.events.splice(idx, 1);
    await storage.saveEvents(this.events);
  }

  getEventCountsByDate() {
    const counts = {};
    for (const e of this.events) {
      counts[e.date] = (counts[e.date] || 0) + 1;
    }
    return counts;
  }

  _generateId() {
    return Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8);
  }
}
