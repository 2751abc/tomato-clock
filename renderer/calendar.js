// CalendarGrid — renders the mini month calendar in the left panel

class CalendarGrid {
  constructor(containerEl) {
    this.container = containerEl;
    const todayStr = today();
    const parsed = parseDate(todayStr);
    this.year = parsed.year;
    this.month = parsed.month;
    this.selectedDate = todayStr;
    this.onDateSelected = null; // callback(dateStr)
  }

  render() {
    const label = getMonthYearLabel(this.year, this.month);
    const daysCount = daysInMonth(this.year, this.month);
    const firstDay = firstDayOfMonth(this.year, this.month);
    // Build week rows
    let cells = '';
    // Empty cells before the 1st
    for (let i = 0; i < firstDay; i++) {
      cells += '<div class="cal-cell cal-cell-empty"></div>';
    }
    for (let d = 1; d <= daysCount; d++) {
      const dateStr = formatDateStr(this.year, this.month, d);
      let cls = 'cal-cell cal-cell-day';
      if (isToday(dateStr)) cls += ' cal-today';
      if (dateStr === this.selectedDate) cls += ' cal-selected';
      const eventCount = this._eventCounts ? (this._eventCounts[dateStr] || 0) : 0;
      const dot = eventCount > 0 ? `<span class="cal-dot">${eventCount <= 3 ? '&bull;'.repeat(eventCount) : '3+'}</span>` : '';
      cells += `<div class="${cls}" data-date="${dateStr}">${d}${dot}</div>`;
    }

    this.container.innerHTML = `
      <div class="cal-header">
        <button class="btn-icon cal-nav" data-dir="prev">&lsaquo;</button>
        <span class="cal-label">${label}</span>
        <button class="btn-icon cal-nav" data-dir="next">&rsaquo;</button>
      </div>
      <div class="cal-weekdays">
        <span>Su</span><span>Mo</span><span>Tu</span><span>We</span><span>Th</span><span>Fr</span><span>Sa</span>
      </div>
      <div class="cal-grid">${cells}</div>
    `;

    // Event listeners
    this.container.querySelector('.cal-nav[data-dir="prev"]').addEventListener('click', () => this._navigate(-1));
    this.container.querySelector('.cal-nav[data-dir="next"]').addEventListener('click', () => this._navigate(1));
    this.container.querySelectorAll('.cal-cell-day').forEach(cell => {
      cell.addEventListener('click', () => {
        const ds = cell.dataset.date;
        this.selectDate(ds);
        if (this.onDateSelected) this.onDateSelected(ds);
      });
    });
  }

  setEventCounts(counts) {
    this._eventCounts = counts;
  }

  selectDate(dateStr) {
    this.selectedDate = dateStr;
    const parsed = parseDate(dateStr);
    this.year = parsed.year;
    this.month = parsed.month;
    this.render();
  }

  getSelectedDate() {
    return this.selectedDate;
  }

  _navigate(dir) {
    const result = dir === -1 ? prevMonth(this.year, this.month) : nextMonth(this.year, this.month);
    this.year = result.year;
    this.month = result.month;
    this.render();
  }
}
