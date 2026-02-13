// Razorpay integration for Trading Scripts E-commerce Platform

document.addEventListener('DOMContentLoaded', function() {
    const checkoutButton = document.getElementById('checkout-button');

    if (checkoutButton) {
        checkoutButton.addEventListener('click', function(e) {
            e.preventDefault();

            // Show loading state
            checkoutButton.disabled = true;
            checkoutButton.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Processing...';

            // Create order on server
            fetch('/user/checkout', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                credentials: 'same-origin'
            })
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    throw new Error(data.error);
                }

                // Initialize Razorpay checkout
                const options = {
                    key: RazorpayKeyId, // This should be set in the template
                    amount: data.amount,
                    currency: data.currency,
                    name: 'wealthify.org.in',
                    description: 'Purchase of Trading Indicators',
                    image: window.location.origin + '/static/img/logo.svg', // Company logo 
                    order_id: data.order_id,
                    handler: function(response) {
                        // Show processing message
                        document.getElementById('payment-status').innerHTML = `
                            <div class="alert alert-info">
                                <div class="d-flex align-items-center">
                                    <div class="spinner-border spinner-border-sm me-2" role="status"></div>
                                    <div>Processing your payment. Please do not close this window...</div>
                                </div>
                            </div>
                        `;

                        console.log('Razorpay response:', response);

                        // Prepare data exactly as specified in your example
                        const paymentData = {
                            razorpay_payment_id: response.razorpay_payment_id,
                            razorpay_order_id: response.razorpay_order_id, 
                            razorpay_signature: response.razorpay_signature
                            // No plan field needed for our implementation
                        };

                        fetch('/user/payment/verify', {
                            method: 'POST',
                            headers: {
                                'Content-Type': 'application/json',
                                'X-Requested-With': 'XMLHttpRequest'
                            },
                            body: JSON.stringify(paymentData),
                            credentials: 'same-origin'
                        })
                        .then(response => response.json())
                        .then(data => {
                            if (data.success) {
                                // Payment successful - show success message and redirect
                                document.getElementById('payment-status').innerHTML = `
                                    <div class="alert alert-success">
                                        <i class="bi bi-check-circle-fill me-2"></i>
                                        Payment successful! Redirecting to your dashboard...
                                    </div>
                                `;

                                setTimeout(() => {
                                    window.location.href = '/user/dashboard';
                                }, 2000);
                            } else {
                                // Payment failed - show error
                                document.getElementById('payment-status').innerHTML = `
                                    <div class="alert alert-danger">
                                        <i class="bi bi-exclamation-triangle-fill me-2"></i>
                                        Payment verification failed: ${data.message}
                                        <button type="button" class="btn btn-outline-danger btn-sm mt-2" onclick="window.location.reload()">
                                            Try Again
                                        </button>
                                    </div>
                                `;
                                checkoutButton.disabled = false;
                                checkoutButton.innerHTML = 'Proceed to Payment';
                            }
                        })
                        .catch(error => {
                            console.error('Error during payment verification:', error);
                            document.getElementById('payment-status').innerHTML = `
                                <div class="alert alert-danger">
                                    <i class="bi bi-exclamation-triangle-fill me-2"></i>
                                    Error verifying payment: ${error.message}
                                    <button type="button" class="btn btn-outline-danger btn-sm mt-2" onclick="window.location.reload()">
                                        Try Again
                                    </button>
                                </div>
                            `;
                            checkoutButton.disabled = false;
                            checkoutButton.innerHTML = 'Proceed to Payment';
                        });
                    },
                    prefill: {
                        name: document.querySelector('[data-user-name]')?.dataset.userName || '',
                        email: document.querySelector('[data-user-email]')?.dataset.userEmail || '',
                        contact: document.querySelector('[data-user-contact]')?.dataset.userContact || ''
                    },
                    theme: {
                        color: '#0d6efd'
                    }
                };

                const razorpayInstance = new Razorpay(options);

                // Add payment failed handler as in the example
                razorpayInstance.on('payment.failed', function (response){
                    console.error('Payment failed:', response.error);

                    // Show error message with details
                    document.getElementById('payment-status').innerHTML = `
                        <div class="alert alert-danger">
                            <i class="bi bi-exclamation-triangle-fill me-2"></i>
                            <strong>Payment Failed</strong>
                            <p class="mb-1">Error Code: ${response.error.code}</p>
                            <p class="mb-1">Description: ${response.error.description}</p>
                            <p class="mb-1">Reason: ${response.error.reason}</p>
                            <button type="button" class="btn btn-outline-danger btn-sm mt-2" onclick="window.location.reload()">
                                Try Again
                            </button>
                        </div>
                    `;
                });

                razorpayInstance.open();

                // Re-enable button
                checkoutButton.disabled = false;
                checkoutButton.innerHTML = 'Proceed to Payment';
            })
            .catch(error => {
                console.error('Error creating order:', error);

                // Show error message
                document.getElementById('payment-status').innerHTML = `
                    <div class="alert alert-danger">
                        <i class="bi bi-exclamation-triangle-fill me-2"></i>
                        Error creating order: ${error.message}
                        <button type="button" class="btn btn-outline-danger btn-sm mt-2" onclick="window.location.reload()">
                            Try Again
                        </button>
                    </div>
                `;

                // Re-enable button
                checkoutButton.disabled = false;
                checkoutButton.innerHTML = 'Proceed to Payment';
            });
        });
    }
});