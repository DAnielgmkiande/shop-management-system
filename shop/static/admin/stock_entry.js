// stock_entry.js
function openEditForm(productId, productName, quantity) {
    document.getElementById('edit-product-id').value = productId;
    document.getElementById('edit-product-name').value = productName;
    document.getElementById('edit-quantity').value = quantity;
    document.getElementById('edit-form').style.display = 'block';
}

function closeEditForm() {
    document.getElementById('edit-form').style.display = 'none';
}

window.onload = function() {
    const editBtns = document.querySelectorAll('.edit-btn');
    editBtns.forEach(function(btn) {
        btn.onclick = function() {
            openEditForm(this.dataset.id, this.dataset.name, this.dataset.quantity);
        };
    });
    document.getElementById('close-edit').onclick = closeEditForm;
};
