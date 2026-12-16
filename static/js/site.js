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

})();
