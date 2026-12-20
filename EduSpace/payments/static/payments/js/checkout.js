(() => {
    const form = document.getElementById('moyasarForm');
    if (!form) return;

    const data = form.dataset;
    if (!window.Moyasar) {
        const alert = document.createElement('p');
        alert.className = 'alert alert-danger';
        alert.textContent = data.language === 'ar'
            ? 'تعذر تحميل ميسر. حدّث الصفحة وحاول مجددًا.'
            : 'Could not load Moyasar. Refresh the page and try again.';
        form.appendChild(alert);
        return;
    }

    window.Moyasar.init({
        element: '#moyasarForm',
        amount: Number(data.amount),
        currency: 'SAR',
        description: 'EduSpace booking #' + data.booking,
        publishable_api_key: data.key,
        callback_url: data.callback,
        supported_networks: ['mada', 'visa', 'mastercard'],
        methods: ['creditcard'],
        language: data.language,
        metadata: {
            eduspace_payment_id: data.payment,
            eduspace_booking_id: data.booking,
            eduspace_user_id: data.organizer
        }
    });

    // Fill a sandbox-approved card so the test checkout is quick to present.
    const demoCardButton = document.querySelector('[data-fill-demo-card]');
    if (demoCardButton) {
        demoCardButton.addEventListener('click', () => {
            const demoValues = [
                ['#mysr-cc-name', 'Test User'],
                ['#mysr-cc-number', '4111111111111111'],
                ['#mysr-cc-exp', '12/30'],
                ['#mysr-cc-csc', '123']
            ];
            const fields = demoValues.map(([selector]) => document.querySelector(selector));
            if (fields.some((field) => !field)) {
                demoCardButton.textContent = data.language === 'ar'
                    ? 'تعذر تعبئة البطاقة؛ حدّث الصفحة وحاول مرة أخرى.'
                    : 'Could not fill the test card. Refresh and try again.';
                return;
            }
            demoValues.forEach(([selector, value]) => {
                const field = document.querySelector(selector);
                const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                setter.call(field, value);
                field.dispatchEvent(new Event('input', { bubbles: true }));
                field.dispatchEvent(new Event('change', { bubbles: true }));
            });
        });
    }
})();
