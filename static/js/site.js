(() => {
    const root = document.documentElement;
    const toggle = document.getElementById('themeToggle');

    // Apply and save the theme preference
    const applyTheme = (theme) => {
        root.dataset.bsTheme = theme;
        try {
            localStorage.setItem('eduspace-theme', theme);
        } catch (error) {
            // Keep the theme active if storage is unavailable
        }

        // Update the icon and accessible label
        const icon = toggle?.querySelector('i');
        if (icon) icon.className = theme === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
        if (toggle) {
            toggle.setAttribute('aria-pressed', String(theme === 'dark'));
            const arabic = root.lang === 'ar';
            toggle.setAttribute('aria-label', theme === 'dark' ?
                (arabic ? 'التبديل إلى المظهر الفاتح' : 'Switch to light mode') :
                (arabic ? 'التبديل إلى المظهر الداكن' : 'Switch to dark mode'));
        }
    };

    // Apply the saved theme on load
    applyTheme(root.dataset.bsTheme || 'light');
    toggle?.addEventListener('click', () =>
        // Toggle light and dark modes
        applyTheme(root.dataset.bsTheme === 'dark' ? 'light' : 'dark'));

    // Confirm before submitting marked forms
    document.querySelectorAll('form[data-confirm]').forEach((form) => {
        form.addEventListener('submit', (event) => {
            if (!window.confirm(form.dataset.confirm)) event.preventDefault();
        });
    });

    // Set the earliest valid end time from the selected start time
    document.querySelectorAll('form[data-time-range]').forEach((form) => {
        const startTime = form.querySelector('input[name="start_time"]');
        const endTime = form.querySelector('input[name="end_time"]');
        if (!startTime || !endTime) return;

        if (form.hasAttribute('data-whole-hours')) {
            startTime.min = '08:00';
            startTime.max = '21:00';
            startTime.step = '3600';
            endTime.min = '09:00';
            endTime.max = '22:00';
            endTime.step = '3600';

            const updateHourlyEndTime = () => {
                if (!startTime.value) {
                    endTime.min = '09:00';
                    endTime.disabled = false;
                    return;
                }
                const [hours, minutes] = startTime.value.split(':').map(Number);
                const nextHour = hours + 1;
                if (minutes !== 0 || nextHour > 22) {
                    endTime.value = '';
                    endTime.disabled = true;
                    return;
                }
                endTime.min = String(nextHour).padStart(2, '0') + ':00';
                endTime.disabled = false;
                if (endTime.value &&
                    (endTime.value <= startTime.value || endTime.value > '22:00')) {
                    endTime.value = '';
                }
            };

            startTime.addEventListener('input', updateHourlyEndTime);
            startTime.addEventListener('change', updateHourlyEndTime);
            updateHourlyEndTime();
            return;
        }

        const rangeStart = form.dataset.rangeStart || '08:00';
        const rangeEnd = form.dataset.rangeEnd || '22:00';
        const rangeStartParts = rangeStart.split(':').map(Number);
        const rangeEndParts = rangeEnd.split(':').map(Number);
        const rangeStartMinutes = rangeStartParts[0] * 60 + rangeStartParts[1];
        const rangeEndMinutes = rangeEndParts[0] * 60 + rangeEndParts[1];
        const formatTime = (minutes) =>
            String(Math.floor(minutes / 60)).padStart(2, '0') + ':' +
            String(minutes % 60).padStart(2, '0');

        startTime.min = rangeStart;
        startTime.max = formatTime(rangeEndMinutes - 1);
        endTime.max = rangeEnd;

        const updateEndTimeLimit = () => {
            endTime.setCustomValidity('');
            if (!startTime.value) {
                endTime.min = formatTime(rangeStartMinutes + 1);
                endTime.disabled = false;
                if (endTime.value &&
                    (endTime.value < endTime.min || endTime.value > rangeEnd)) {
                    endTime.value = '';
                }
                return;
            }

            const [hours, minutes] = startTime.value.split(':').map(Number);
            const nextMinute = hours * 60 + minutes + 1;
            if (nextMinute > rangeEndMinutes) {
                endTime.value = '';
                endTime.min = rangeEnd;
                endTime.disabled = true;
                return;
            }

            endTime.min = formatTime(Math.max(rangeStartMinutes + 1, nextMinute));
            endTime.disabled = false;

            if (endTime.value &&
                (endTime.value <= startTime.value || endTime.value > rangeEnd)) {
                endTime.value = '';
            }
        };

        startTime.addEventListener('input', updateEndTimeLimit);
        startTime.addEventListener('change', updateEndTimeLimit);
        updateEndTimeLimit();
    });

    // Keep changes local until the visitor applies the range.
    document.querySelectorAll('[data-search-hours]').forEach(form => {
        const day = form.querySelector('#date');
        const dialog = form.querySelector('#searchHours');
        const trigger = form.querySelector('#showHours');
        const grid = dialog.querySelector('.search-hour-grid');
        const apply = dialog.querySelector('[data-apply]');
        const from = form.elements.start_time;
        const to = form.elements.end_time;
        const ar = root.lang === 'ar';
        const label = trigger.querySelector('span');
        const placeholder = label.textContent;
        const clock = h => String(h).padStart(2, '0') + ':00';
        const range = (a, b) => ar ? 'من ' + a + ' إلى ' + b : a + ' – ' + b;
        let start, end, first;

        function refresh() {
            trigger.hidden = !day.value;
            label.textContent = from.value && to.value ? range(from.value, to.value) : placeholder;
        }

        function clearHours() {
            from.value = to.value = '';
            refresh();
        }

        function draw() {
            const pickingEnd = start && !end;
            apply.disabled = !end;
            let hint = ar ? 'اختر ساعة البداية' : 'Choose a start hour';
            if (first >= 22) hint = ar ? 'انتهت ساعات العمل لهذا اليوم' : 'No hours left today';
            if (pickingEnd) hint = ar ? 'اختر النهاية بعد ' + clock(start) : 'Choose an end after ' + clock(start);
            if (end) hint = range(clock(start), clock(end));
            dialog.querySelector('[data-summary]').textContent = hint;
            Array.from(grid.children).forEach((button, i) => {
                const h = i + 8;
                button.disabled = h < first || (pickingEnd ? h < start : h === 22);
                button.classList.toggle('between', h > start && h < end);
                button.setAttribute('aria-pressed', String(h === start || h === end));
            });
        }

        for (let h = 8; h <= 22; h++) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = clock(h);
            button.onclick = () => {
                if (start && !end && h > start) end = h;
                else {
                    start = h === start && !end ? null : h;
                    end = null;
                }
                draw();
            };
            grid.append(button);
        }

        // Use the venue timezone even when the visitor is abroad.
        trigger.onclick = () => {
            const parts = new Intl.DateTimeFormat('en-GB', {
                timeZone: 'Asia/Riyadh', hourCycle: 'h23', hour: '2-digit',
                year: 'numeric', month: '2-digit', day: '2-digit'
            }).formatToParts(new Date());
            const now = Object.fromEntries(parts.map(p => [p.type, p.value]));
            const today = [now.year, now.month, now.day].join('-');
            first = day.value === today ? Math.max(8, Number(now.hour) + 1) : 8;
            start = Number(from.value.slice(0, 2));
            end = Number(to.value.slice(0, 2));
            if (start < first || end <= start || end > 22) start = end = null;
            dialog.querySelector('[data-day]').textContent = day.value;
            draw();
            dialog.showModal();
        };
        dialog.querySelector('.btn-close').onclick = () => dialog.close();
        dialog.querySelector('[data-clear]').onclick = () => {
            clearHours();
            dialog.close();
        };
        apply.onclick = () => {
            from.value = clock(start);
            to.value = clock(end);
            refresh();
            dialog.close();
        };
        day.addEventListener('change', clearHours);
        refresh();
    });

    // Choose full-hour boundaries inside an available period
    document.querySelectorAll('[data-hour-picker]').forEach((picker) => {
        const range = picker.closest('.availability-range');
        const toggle = range.querySelector('[data-hour-toggle]');
        const choices = Array.from(picker.querySelectorAll('.hour-choice'));
        const message = picker.querySelector('[data-hour-message]');
        const continueButton = picker.querySelector('[data-hour-continue]');
        const arabic = root.lang === 'ar';
        let startIndex = null;
        let endIndex = null;

        toggle.addEventListener('click', () => {
            picker.hidden = !picker.hidden;
            toggle.setAttribute('aria-expanded', String(!picker.hidden));
        });

        const updateSelection = () => {
            choices.forEach((choice, index) => {
                const selected = startIndex !== null && endIndex !== null &&
                    index >= startIndex && index <= endIndex;
                choice.classList.toggle('is-selected', selected);
                choice.classList.toggle('is-start', index === startIndex);
                choice.classList.toggle('is-end', index === endIndex);
                choice.setAttribute('aria-pressed', String(selected || index === startIndex));
            });

            const ready = startIndex !== null && endIndex !== null;
            continueButton.disabled = !ready;
            if (ready) {
                message.textContent = arabic ?
                    `الوقت المحدد: من ${choices[startIndex].dataset.hour} إلى ${choices[endIndex].dataset.hour}` :
                    `Selected time: ${choices[startIndex].dataset.hour} to ${choices[endIndex].dataset.hour}`;
            } else if (startIndex !== null) {
                message.textContent = arabic ?
                    `البداية ${choices[startIndex].dataset.hour}. اختر ساعة نهاية بعدها.` :
                    `Start at ${choices[startIndex].dataset.hour}. Choose a later end hour.`;
            } else {
                message.textContent = arabic ?
                    'اختر ساعة البداية ثم ساعة نهاية بعدها.' :
                    'Select a start hour, then a later end hour.';
            }
        };

        choices.forEach((choice, index) => {
            choice.addEventListener('click', () => {
                if (startIndex === null || endIndex !== null) {
                    startIndex = index;
                    endIndex = null;
                } else if (index <= startIndex) {
                    startIndex = index;
                } else {
                    endIndex = index;
                }
                updateSelection();
            });
        });

        continueButton.addEventListener('click', () => {
            if (startIndex === null || endIndex === null) return;
            const destination = new URL(picker.dataset.bookUrl, window.location.origin);
            destination.searchParams.set('date', picker.dataset.selectedDate);
            destination.searchParams.set('start_time', choices[startIndex].dataset.hour);
            destination.searchParams.set('end_time', choices[endIndex].dataset.hour);
            window.location.assign(destination.toString());
        });
    });

})();
