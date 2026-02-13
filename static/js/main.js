// Main JavaScript file for Trading Scripts E-commerce Platform

document.addEventListener("DOMContentLoaded", function () {
    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(
        document.querySelectorAll('[data-bs-toggle="tooltip"]'),
    );
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Initialize popovers
    var popoverTriggerList = [].slice.call(
        document.querySelectorAll('[data-bs-toggle="popover"]'),
    );
    popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });

    // Handle add to cart buttons
    const addToCartButtons = document.querySelectorAll(".add-to-cart-btn");
    addToCartButtons.forEach((button) => {
        button.addEventListener("click", function () {
            button.disabled = true;
            button.innerHTML =
                '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Adding...';
            button.closest("form").submit();
        });
    });

    // Handle remove from cart buttons
    const removeFromCartButtons = document.querySelectorAll(
        ".remove-from-cart-btn",
    );
    removeFromCartButtons.forEach((button) => {
        button.addEventListener("click", function () {
            button.disabled = true;
            button.innerHTML =
                '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>';
            button.closest("form").submit();
        });
    });

    // Flash message auto-dismiss
    setTimeout(function () {
        const flashMessages = document.querySelectorAll(".alert-dismissible");
        flashMessages.forEach((element) => {
            const bsAlert = new bootstrap.Alert(element);
            bsAlert.close();
        });
    }, 5000);

    // Enable password toggling
    const toggleButtons = document.querySelectorAll(".password-toggle");
    toggleButtons.forEach((button) => {
        button.addEventListener("click", function () {
            const passwordField = document.querySelector(
                button.getAttribute("data-target"),
            );
            const type =
                passwordField.getAttribute("type") === "password"
                    ? "text"
                    : "password";
            passwordField.setAttribute("type", type);

            // Toggle icon
            const icon = button.querySelector("i");
            if (type === "text") {
                icon.classList.remove("bi-eye");
                icon.classList.add("bi-eye-slash");
            } else {
                icon.classList.remove("bi-eye-slash");
                icon.classList.add("bi-eye");
            }
        });
    });

    // Featured Scripts Auto Scrolling
    function initScriptScrolling() {
        const container = document.querySelector(".scripts-wrapper");
        if (!container) return;

        const items = container.querySelectorAll(".script-item");
        const totalPages = Math.ceil(items.length / 3);
        let currentPage = 0;

        function scrollToNextPage() {
            currentPage = (currentPage + 1) % totalPages;
            const scrollAmount = container.offsetWidth * currentPage;
            container.scrollTo({
                left: scrollAmount,
                behavior: 'smooth'
            });
        }

        // Auto scroll every 3 seconds
        setInterval(scrollToNextPage, 3000);

        // Hide navigation buttons if they exist
        const navigationButtons = document.querySelectorAll(".script-nav-btn");
        if (navigationButtons.length) {
            navigationButtons.forEach((btn) => {
                btn.style.display = "none";
            });
        }
    }

    // Initialize script scrolling directly - FIX: removed nested DOMContentLoaded listener
    initScriptScrolling();

    // Script feature toggle in script detail
    const featureButton = document.getElementById("toggle-features");
    if (featureButton) {
        featureButton.addEventListener("click", function () {
            const featuresSection = document.getElementById("script-features");
            if (featuresSection.style.display === "none") {
                featuresSection.style.display = "block";
                featureButton.textContent = "Hide Features";
            } else {
                featuresSection.style.display = "none";
                featureButton.textContent = "Show Features";
            }
        });
    }

    // Preview images for admin script creation/editing
    const imageUrlInput = document.getElementById("image_url");
    const imagePreview = document.getElementById("image-preview");

    if (imageUrlInput && imagePreview) {
        imageUrlInput.addEventListener("input", function () {
            const url = imageUrlInput.value.trim();
            if (url) {
                imagePreview.src = url;
                imagePreview.style.display = "block";
                imagePreview.onerror = function () {
                    imagePreview.style.display = "none";
                    imagePreview.src = "#";
                };
            } else {
                imagePreview.style.display = "none";
                imagePreview.src = "#";
            }
        });

        // Trigger on page load to show existing image
        if (imageUrlInput.value.trim()) {
            imagePreview.src = imageUrlInput.value.trim();
            imagePreview.style.display = "block";
        }
    }
});