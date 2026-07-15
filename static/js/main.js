/**
 * WealthifyAI - Client-Side Interactivity
 * Beginner-friendly code with rich comments explaining DOM manipulations,
 * event listeners, and interactive UI animations.
 */

document.addEventListener('DOMContentLoaded', () => {
    const card = document.querySelector('.card');
    const form = document.querySelector('.waitlist-form');
    const emailInput = document.querySelector('.email-input');
    const submitBtn = document.querySelector('.submit-btn');

    // 1. Dynamic Cursor-Tracking Glow Effect
    // As the mouse moves, we will adjust the positions of the background glow spots
    // to follow the cursor, adding a premium, interactive depth.
    document.addEventListener('mousemove', (e) => {
        const x = e.clientX;
        const y = e.clientY;

        // We can pass the cursor position as CSS custom properties (variables)
        // onto the document root. This allows us to access it in our CSS if we want,
        // or manipulate elements directly.
        document.documentElement.style.setProperty('--mouse-x', `${x}px`);
        document.documentElement.style.setProperty('--mouse-y', `${y}px`);

        // Gently translate the glow spots based on cursor position
        const spot1 = document.querySelector('.glow-spot-1');
        const spot2 = document.querySelector('.glow-spot-2');

        if (spot1 && spot2) {
            // Calculating offsets (moving the spots slightly in the direction of the cursor)
            const moveX1 = (x - window.innerWidth / 2) * 0.05;
            const moveY1 = (y - window.innerHeight / 2) * 0.05;
            
            const moveX2 = (x - window.innerWidth / 2) * -0.03;
            const moveY2 = (y - window.innerHeight / 2) * -0.03;

            spot1.style.transform = `translate(${moveX1}px, ${moveY1}px)`;
            spot2.style.transform = `translate(${moveX2}px, ${moveY2}px)`;
        }
    });

    // 2. Interactive Glassmorphic Card Parallax Tilt
    // Tilts the landing card slightly towards the mouse pointer.
    if (card) {
        card.addEventListener('mousemove', (e) => {
            const rect = card.getBoundingClientRect();
            
            // Mouse position relative to the card's dimensions (from -0.5 to 0.5)
            const x = (e.clientX - rect.left) / rect.width - 0.5;
            const y = (e.clientY - rect.top) / rect.height - 0.5;
            
            // Limit tilt rotation to max 4 degrees
            const rotateX = -y * 8; 
            const rotateY = x * 8;

            card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale(1.01)`;
        });

        // Reset the tilt when the cursor leaves the card
        card.addEventListener('mouseleave', () => {
            card.style.transform = 'perspective(1000px) rotateX(0deg) rotateY(0deg) scale(1)';
            card.style.transition = 'transform 0.5s cubic-bezier(0.16, 1, 0.3, 1)';
        });
        
        card.addEventListener('mouseenter', () => {
            card.style.transition = 'none'; // Disable transition for direct response during hover
        });
    }

    // 3. Subscription/Waitlist Form Interaction
    // Simulates an API call to save the user's email address.
    if (form) {
        form.addEventListener('submit', (e) => {
            e.preventDefault(); // Prevent standard page reload

            const email = emailInput.value.trim();

            // Simple basic email format verification
            if (!email || !email.includes('@')) {
                alert('Please enter a valid email address.');
                return;
            }

            // Change button state to indicate work is happening
            const originalBtnText = submitBtn.innerHTML;
            submitBtn.innerHTML = 'Signing up...';
            submitBtn.disabled = true;

            // Simulate server network latency (1.5 seconds)
            setTimeout(() => {
                // Animate the form container out of view, and replace with a success message
                form.style.opacity = '0';
                form.style.transform = 'scale(0.95)';
                
                setTimeout(() => {
                    form.innerHTML = `
                        <div style="color: var(--accent-wealth); font-weight: 600; font-size: 15px; padding: 10px;">
                            🎉 You're on the list! We will notify you at <strong>${email}</strong>.
                        </div>
                    `;
                    form.style.opacity = '1';
                    form.style.transform = 'scale(1)';
                    form.style.background = 'hsla(158, 85%, 45%, 0.05)';
                    form.style.borderColor = 'var(--accent-wealth)';
                }, 300);

            }, 1500);
        });
    }
});
