// Common JavaScript functions for the application

// Auto-close alert messages after 5 seconds
document.addEventListener('DOMContentLoaded', function() {
    setTimeout(function() {
        const alerts = document.querySelectorAll('.alert');
        alerts.forEach(function(alert) {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);
});

// Function to update project completion progress bars
function updateProgressBars() {
    const progressBars = document.querySelectorAll('.progress-bar[data-progress]');
    progressBars.forEach(function(bar) {
        const progress = parseInt(bar.getAttribute('data-progress'));
        bar.style.width = progress + '%';
        bar.setAttribute('aria-valuenow', progress);
        bar.textContent = progress + '%';
        
        // Update color based on progress
        bar.classList.remove('bg-danger', 'bg-warning', 'bg-success');
        if (progress < 25) {
            bar.classList.add('bg-danger');
        } else if (progress < 75) {
            bar.classList.add('bg-warning');
        } else {
            bar.classList.add('bg-success');
        }
    });
}

// Helper function to show success message
function showSuccessMessage(message) {
    const messageContainer = document.querySelector('#message-container');
    if (messageContainer) {
        messageContainer.innerHTML = `
            <div class="alert alert-success alert-dismissible fade show">
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
        
        // Auto-close after 3 seconds
        setTimeout(function() {
            const alert = messageContainer.querySelector('.alert');
            if (alert) {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            }
        }, 3000);
    }
}

// Helper function to show error message
function showErrorMessage(message) {
    const messageContainer = document.querySelector('#message-container');
    if (messageContainer) {
        messageContainer.innerHTML = `
            <div class="alert alert-danger alert-dismissible fade show">
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
        
        // Auto-close after 5 seconds
        setTimeout(function() {
            const alert = messageContainer.querySelector('.alert');
            if (alert) {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            }
        }, 5000);
    }
}

// Function to handle part quantity updates
function updatePartQuantity(projectPartId, element) {
    const quantity = element.value;
    const formData = new FormData();
    formData.append('quantity', quantity);
    
    fetch(`/production/mark-part-received/${projectPartId}`, {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Update part progress
            const progressBar = document.querySelector(`#part-progress-${projectPartId}`);
            if (progressBar) {
                progressBar.style.width = data.completion_percentage + '%';
                progressBar.setAttribute('aria-valuenow', data.completion_percentage);
                progressBar.textContent = data.completion_percentage + '%';
                
                // Update color based on progress
                progressBar.classList.remove('bg-danger', 'bg-warning', 'bg-success');
                if (data.completion_percentage < 25) {
                    progressBar.classList.add('bg-danger');
                } else if (data.completion_percentage < 75) {
                    progressBar.classList.add('bg-warning');
                } else {
                    progressBar.classList.add('bg-success');
                }
            }
            
            // Update project progress
            const projectProgress = document.querySelector('#project-completion-progress');
            if (projectProgress) {
                projectProgress.style.width = data.project_completion + '%';
                projectProgress.setAttribute('aria-valuenow', data.project_completion);
                projectProgress.textContent = data.project_completion + '%';
            }
            
            // Show success message
            showSuccessMessage('Ilość części została zaktualizowana.');
        }
    })
    .catch(error => {
        console.error('Error updating part quantity:', error);
        showErrorMessage('Błąd podczas aktualizacji ilości części.');
    });
}

// Function to handle manual part quantity updates
function updateManualPartQuantity(manualPartId, element) {
    const quantity = element.value;
    const formData = new FormData();
    formData.append('quantity', quantity);
    
    fetch(`/production/mark-manual-part-received/${manualPartId}`, {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Update part progress
            const progressBar = document.querySelector(`#manual-part-progress-${manualPartId}`);
            if (progressBar) {
                progressBar.style.width = data.completion_percentage + '%';
                progressBar.setAttribute('aria-valuenow', data.completion_percentage);
                progressBar.textContent = data.completion_percentage + '%';
                
                // Update color based on progress
                progressBar.classList.remove('bg-danger', 'bg-warning', 'bg-success');
                if (data.completion_percentage < 25) {
                    progressBar.classList.add('bg-danger');
                } else if (data.completion_percentage < 75) {
                    progressBar.classList.add('bg-warning');
                } else {
                    progressBar.classList.add('bg-success');
                }
            }
            
            // Update project manual parts progress
            const projectProgress = document.querySelector('#project-manual-completion-progress');
            if (projectProgress) {
                projectProgress.style.width = data.project_manual_completion + '%';
                projectProgress.setAttribute('aria-valuenow', data.project_manual_completion);
                projectProgress.textContent = data.project_manual_completion + '%';
            }
            
            // Show success message
            showSuccessMessage('Ilość części została zaktualizowana.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showErrorMessage('Błąd podczas aktualizacji ilości części.');
    });
}

// Function to update supplier parts in order form
function updateSupplierParts(projectId, supplierId) {
    if (!supplierId) return;
    
    const partsContainer = document.querySelector('#parts-list-container');
    if (!partsContainer) return;
    
    fetch(`/production/parts-by-supplier/${projectId}/${supplierId}`)
    .then(response => response.json())
    .then(data => {
        let html = '<ul class="list-group mt-3">';
        
        if (data.length === 0) {
            html = '<div class="alert alert-info">Brak części od tego dostawcy.</div>';
        } else {
            data.forEach(part => {
                html += `
                    <li class="list-group-item d-flex justify-content-between align-items-center">
                        ${part.name}
                        <span class="badge bg-primary rounded-pill">${part.required_quantity}</span>
                    </li>
                `;
            });
            html += '</ul>';
        }
        
        partsContainer.innerHTML = html;
    })
    .catch(error => {
        console.error('Error fetching supplier parts:', error);
        partsContainer.innerHTML = '<div class="alert alert-danger">Błąd podczas ładowania części.</div>';
    });
}

// Function to mark parts as ordered
function markPartsAsOrdered(projectId, supplierName) {
    if (!confirm(`Czy na pewno chcesz oznaczyć wszystkie części od dostawcy ${supplierName} jako zamówione?`)) {
        return;
    }
    
    fetch(`/production/mark-parts-ordered/${projectId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            supplier_name: supplierName
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showSuccessMessage(data.message);
            // Reload page after 2 seconds to show updated status
            setTimeout(() => {
                window.location.reload();
            }, 2000);
        } else {
            showErrorMessage(data.message || 'Wystąpił błąd podczas oznaczania części jako zamówione.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showErrorMessage('Błąd podczas komunikacji z serwerem.');
    });
}

// Function to toggle all checkboxes in manual parts order form
function toggleAllParts(checkbox) {
    const partCheckboxes = document.querySelectorAll('input[name="selected_parts"]');
    partCheckboxes.forEach(cb => {
        cb.checked = checkbox.checked;
    });
}

// Function to filter parts by category
function filterPartsByCategory(categoryId) {
    const allParts = document.querySelectorAll('.part-item');
    
    allParts.forEach(part => {
        if (categoryId === '' || part.dataset.categoryId === categoryId) {
            part.style.display = '';
        } else {
            part.style.display = 'none';
        }
    });
    
    // Update active state of filter buttons
    document.querySelectorAll('.category-filter').forEach(btn => {
        btn.classList.remove('active');
    });
    
    if (categoryId === '') {
        document.querySelector('.category-filter[data-category-id=""]').classList.add('active');
    } else {
        document.querySelector(`.category-filter[data-category-id="${categoryId}"]`).classList.add('active');
    }
}

// Function to search parts by name
function searchParts(searchTerm) {
    const allParts = document.querySelectorAll('.part-item');
    const term = searchTerm.toLowerCase();
    
    allParts.forEach(part => {
        const partName = part.querySelector('.part-name').textContent.toLowerCase();
        if (partName.includes(term)) {
            part.style.display = '';
        } else {
            part.style.display = 'none';
        }
    });
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    updateProgressBars();
    
    // Initialize supplier selector for order form
    const supplierSelect = document.querySelector('#supplier_id');
    if (supplierSelect) {
        const projectId = supplierSelect.getAttribute('data-project-id');
        supplierSelect.addEventListener('change', function() {
            updateSupplierParts(projectId, this.value);
        });
        
        // Trigger change event to load parts for initial selection
        if (supplierSelect.value) {
            updateSupplierParts(projectId, supplierSelect.value);
        }
    }
    
    // Initialize search input
    const searchInput = document.querySelector('#parts-search');
    if (searchInput) {
        searchInput.addEventListener('input', function() {
            searchParts(this.value);
        });
    }
    
    // Initialize category filter buttons
    const categoryFilters = document.querySelectorAll('.category-filter');
    categoryFilters.forEach(btn => {
        btn.addEventListener('click', function() {
            filterPartsByCategory(this.dataset.categoryId);
        });
    });
    
    // Add message container if it doesn't exist
    if (!document.querySelector('#message-container')) {
        const container = document.createElement('div');
        container.id = 'message-container';
        container.style.position = 'fixed';
        container.style.top = '20px';
        container.style.right = '20px';
        container.style.zIndex = '9999';
        container.style.maxWidth = '400px';
        document.body.appendChild(container);
    }
    
    // Initialize tooltips if Bootstrap tooltips are available
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    if (typeof bootstrap !== 'undefined' && bootstrap.Tooltip) {
        tooltipTriggerList.map(function (tooltipTriggerEl) {
            return new bootstrap.Tooltip(tooltipTriggerEl);
        });
    }
    
    // Initialize popovers if Bootstrap popovers are available
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    if (typeof bootstrap !== 'undefined' && bootstrap.Popover) {
        popoverTriggerList.map(function (popoverTriggerEl) {
            return new bootstrap.Popover(popoverTriggerEl);
        });
    }
});