/**
 * WealthifyAI - Client-Side Multi-Step Form Wizard
 * Manages slide views, inputs validations, and review panel summary updates.
 */

document.addEventListener('DOMContentLoaded', () => {
    // Wealth Planning Form Elements
    const planForm = document.getElementById('wealth-plan-form');
    const checkStocks = document.getElementById('check-stocks');
    const checkFunds = document.getElementById('check-funds');
    const conditionalSection = document.getElementById('conditional-stocks-funds');
    const interestChecks = document.querySelectorAll('.interest-check');

    // Wizard Step Navigation Nodes
    const steps = document.querySelectorAll('.wizard-step');
    const prevBtn = document.getElementById('prev-step-btn');
    const nextBtn = document.getElementById('next-step-btn');
    const submitBtn = document.getElementById('plan-submit-button');
    const progressBar = document.getElementById('wizard-progress-bar');
    const stepIndicator = document.getElementById('wizard-step-indicator');
    const stepTitle = document.getElementById('wizard-step-title');

    // Inputs Nodes for Validation
    const incomeInput = document.getElementById('income');
    const goalInput = document.getElementById('goal');
    const durationInput = document.getElementById('duration');
    const stocksFundsInput = document.getElementById('stocks_funds');
    const telegramInput = document.getElementById('telegram');

    let currentStepIndex = 0;
    const stepTitles = [
        "Income & Goal",
        "Plan Duration",
        "Asset Allocation",
        "Review & Submit"
    ];

    // Function to show/hide the stocks/funds symbols text box
    const toggleConditionalInput = () => {
        const isStocksChecked = checkStocks && checkStocks.checked;
        const isFundsChecked = checkFunds && checkFunds.checked;

        if (isStocksChecked || isFundsChecked) {
            conditionalSection.classList.add('show');
            if (stocksFundsInput) {
                stocksFundsInput.required = true;
            }
        } else {
            conditionalSection.classList.remove('show');
            if (stocksFundsInput) {
                stocksFundsInput.required = false;
                stocksFundsInput.value = ''; // Clear value if hidden
            }
        }
    };

    // Listen to changes on checkboxes to expand or collapse section
    if (checkStocks) checkStocks.addEventListener('change', toggleConditionalInput);
    if (checkFunds) checkFunds.addEventListener('change', toggleConditionalInput);

    // Update wizard displays
    const updateWizard = () => {
        // Show/hide steps
        steps.forEach((step, idx) => {
            step.style.display = (idx === currentStepIndex) ? 'block' : 'none';
        });

        // Update progress indicators
        const progressPct = ((currentStepIndex + 1) / steps.length) * 100;
        if (progressBar) progressBar.style.width = `${progressPct}%`;
        if (stepIndicator) stepIndicator.textContent = `STEP ${currentStepIndex + 1}/${steps.length}`;
        if (stepTitle) stepTitle.textContent = stepTitles[currentStepIndex];

        // Back button visibility
        if (prevBtn) {
            prevBtn.style.display = (currentStepIndex === 0) ? 'none' : 'block';
        }

        // Next/Submit visibility
        if (currentStepIndex === steps.length - 1) {
            if (nextBtn) nextBtn.style.display = 'none';
            if (submitBtn) submitBtn.style.display = 'inline-flex';
            
            // Populate summary on Step 4
            populateSummary();
        } else {
            if (nextBtn) nextBtn.style.display = 'inline-flex';
            if (submitBtn) submitBtn.style.display = 'none';
        }
    };

    // Validate active step fields
    const validateStep = (idx) => {
        if (idx === 0) {
            // Income and Goal validation
            const isIncomeOk = incomeInput && incomeInput.reportValidity();
            if (!isIncomeOk) return false;
            
            const isGoalOk = goalInput && goalInput.reportValidity();
            if (!isGoalOk) return false;
            
            return true;
        }
        if (idx === 1) {
            // Duration validation
            return durationInput ? durationInput.reportValidity() : true;
        }
        if (idx === 2) {
            // Checkboxes: at least one checked
            const checkedCount = Array.from(interestChecks).filter(cb => cb.checked).length;
            if (checkedCount === 0) {
                alert('Please select at least one Investment Interest.');
                return false;
            }
            
            // Stocks/Funds ticker box validation (if required)
            if (stocksFundsInput && stocksFundsInput.required) {
                return stocksFundsInput.reportValidity();
            }
            return true;
        }
        return true;
    };

    // Populate Review Summary details
    const populateSummary = () => {
        // Income
        const sumIncome = document.getElementById('summary-income');
        if (sumIncome && incomeInput) {
            const rawVal = parseFloat(incomeInput.value) || 0;
            sumIncome.textContent = `₹${rawVal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
        }

        // Goal
        const sumGoal = document.getElementById('summary-goal');
        if (sumGoal && goalInput) {
            sumGoal.textContent = goalInput.value;
        }

        // Duration
        const sumDuration = document.getElementById('summary-duration');
        if (sumDuration && durationInput) {
            sumDuration.textContent = durationInput.options[durationInput.selectedIndex].text;
        }

        // Selected Interests
        const sumInterests = document.getElementById('summary-interests');
        if (sumInterests) {
            const selected = Array.from(interestChecks)
                .filter(cb => cb.checked)
                .map(cb => cb.value)
                .join(', ');
            sumInterests.textContent = selected;
        }

        // Symbols/Funds
        const sumSymbolsRow = document.getElementById('summary-symbols-row');
        const sumSymbols = document.getElementById('summary-symbols');
        const hasTickers = checkStocks.checked || checkFunds.checked;
        if (sumSymbolsRow && sumSymbols && stocksFundsInput) {
            if (hasTickers && stocksFundsInput.value.trim()) {
                sumSymbolsRow.style.display = 'block';
                sumSymbols.textContent = stocksFundsInput.value.trim();
            } else {
                sumSymbolsRow.style.display = 'none';
            }
        }

        // Telegram
        const sumTelegram = document.getElementById('summary-telegram');
        if (sumTelegram && telegramInput) {
            sumTelegram.textContent = telegramInput.value.trim() ? telegramInput.value.trim() : "Not provided";
        }
    };

    // Next Button listener
    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            if (validateStep(currentStepIndex)) {
                currentStepIndex++;
                updateWizard();
            }
        });
    }

    // Back Button listener
    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            if (currentStepIndex > 0) {
                currentStepIndex--;
                updateWizard();
            }
        });
    }

    // Submit safety check & loading overlay trigger
    if (planForm) {
        planForm.addEventListener('submit', (e) => {
            const checkedCount = Array.from(interestChecks).filter(cb => cb.checked).length;
            if (checkedCount === 0) {
                e.preventDefault();
                alert('Please select at least one Investment Interest.');
                return;
            }
            
            // Prevent immediate submit to allow the browser to paint the overlay
            e.preventDefault();
            
            // Show loading overlay
            const overlay = document.getElementById('loading-overlay');
            if (overlay) {
                overlay.style.display = 'flex';
                
                // Start status rotator
                const statusTexts = [
                    "Fetching live market data...",
                    "Analyzing price trends...",
                    "Consulting AI advisor...",
                    "Finalizing your plan..."
                ];
                let statusIdx = 0;
                const statusEl = document.getElementById('loading-status-text');
                setInterval(() => {
                    statusIdx = (statusIdx + 1) % statusTexts.length;
                    if (statusEl) {
                        statusEl.style.opacity = '0';
                        setTimeout(() => {
                            statusEl.textContent = statusTexts[statusIdx];
                            statusEl.style.opacity = '1';
                        }, 300);
                    }
                }, 1800);
            }
            
            // Submit programmatically after letting the browser paint the overlay
            setTimeout(() => {
                planForm.submit();
            }, 100);
        });
    }

    // Auto-Dismiss Success Alerts
    const successAlert = document.getElementById('success-alert');
    if (successAlert) {
        setTimeout(() => {
            successAlert.style.transition = 'opacity 0.5s ease-out, transform 0.5s ease-out';
            successAlert.style.opacity = '0';
            successAlert.style.transform = 'translateY(-10px)';
            
            setTimeout(() => {
                successAlert.remove();
            }, 500);
        }, 4000);
    }
});
