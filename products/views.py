
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction

from .models import Product
from orders.models import Order, OrderItem, OrderStatusHistory
from accounts.models import CustomerProfile


# =====================================================
# 1. CUSTOMER SAVED ADDRESS
# =====================================================

def get_saved_address(user):
    profile = CustomerProfile.objects.filter(user=user).first()

    if profile:
        return profile.address

    return ''


# =====================================================
# 2. PRODUCT LIST
# =====================================================

def product_list(request):
    products = Product.objects.all().order_by('cylinder_type')

    return render(request, 'products/product_list.html', {
        'products': products
    })


# =====================================================
# 3. DIRECT PRODUCT ORDER
# =====================================================

@login_required
def place_order(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id,
        availability=True
    )

    if request.method == 'POST':

        action = request.POST.get('action')

        delivery_address = request.POST.get(
            'delivery_address', ''
        ).strip()

        payment_method = request.POST.get(
            'payment_method', 'COD'
        )

        try:
            quantity = int(request.POST.get('quantity', 1))
        except (ValueError, TypeError):
            messages.error(request, 'Invalid quantity.')
            return redirect('place_order', product_id=product.id)

        if quantity < 1:
            messages.error(request, 'Quantity must be at least 1.')
            return redirect('place_order', product_id=product.id)

        if quantity > product.stock_quantity:
            messages.error(request, 'Insufficient available stock.')
            return redirect('place_order', product_id=product.id)

        # Add product to shopping cart
        if action == 'cart':

            cart = request.session.get('cart', {})
            product_id_str = str(product.id)

            current_quantity = int(cart.get(product_id_str, 0))
            new_quantity = current_quantity + quantity

            if new_quantity > product.stock_quantity:
                new_quantity = product.stock_quantity

            cart[product_id_str] = new_quantity

            request.session['cart'] = cart
            request.session.modified = True

            return redirect('view_cart')

        # Validate order action
        if action != 'order':
            messages.error(request, 'Invalid order action.')
            return redirect('place_order', product_id=product.id)

        # Allow only supported payment methods
        if payment_method not in ('COD', 'ONLINE_BANKING'):
            messages.error(request, 'Unsupported payment method.')
            return redirect('place_order', product_id=product.id)

        # Billplz requires a customer email address
        if payment_method == 'ONLINE_BANKING' and not request.user.email.strip():
            messages.error(
                request,
                'Please update your email address before using online payment.'
            )
            return redirect('place_order', product_id=product.id)

        if not delivery_address:
            delivery_address = get_saved_address(request.user)

        if not delivery_address:
            messages.error(request, 'Please enter a delivery address.')
            return redirect('place_order', product_id=product.id)

        # Never automatically mark an order as paid
        payment_status = 'PENDING'

        with transaction.atomic():

            # Lock inventory during order creation
            product = get_object_or_404(
                Product.objects.select_for_update(),
                id=product_id
            )

            if (
                not product.availability
                or quantity > product.stock_quantity
                or product.price <= 0
            ):
                messages.error(
                    request,
                    'This product is currently unavailable '
                    'or has insufficient stock.'
                )
                return redirect(
                    'place_order',
                    product_id=product.id
                )

            total_amount = product.price * quantity

            order = Order.objects.create(
                customer=request.user,
                delivery_address=delivery_address,
                current_status='RECEIVED',
                total_amount=total_amount,
                payment_method=payment_method,
                payment_status=payment_status
            )

            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                subtotal=total_amount
            )

            OrderStatusHistory.objects.create(
                order=order,
                status_name='RECEIVED',
                remarks='Order received from customer.'
            )

            product.stock_quantity -= quantity
            product.save(update_fields=['stock_quantity'])

        # Inform customer that online payment is required
        if payment_method == 'ONLINE_BANKING':
            messages.info(
                request,
                'Your order has been created. '
                'Please complete your payment using Billplz.'
            )

        return redirect('order_receipt', order_id=order.id)


    # ==========================================
    # INTELLIGENT ONE-CLICK REORDER
    # ==========================================

    smart_reorder = request.GET.get('reorder') == '1'

    initial_quantity = 1
    previous_quantity = 0
    reorder_message = ''

    if smart_reorder:

        latest_order = Order.objects.filter(
            customer=request.user,
            current_status='DELIVERED'
        ).order_by('-order_date', '-id').first()

        if latest_order:

            previous_quantity = sum(
                OrderItem.objects.filter(
                    order=latest_order,
                    product=product
                ).values_list('quantity', flat=True)
            )

        if previous_quantity > 0:

            initial_quantity = min(
                previous_quantity,
                product.stock_quantity
            )

            if product.stock_quantity <= 0:

                reorder_message = (
                    'Your previously ordered product '
                    'is currently out of stock.'
                )

            elif previous_quantity > product.stock_quantity:

                reorder_message = (
                    f'You previously ordered {previous_quantity} '
                    f'cylinder(s). Only {product.stock_quantity} '
                    'are currently available. Please review '
                    'the adjusted quantity.'
                )

            else:

                reorder_message = (
                    f'Your previous order quantity of '
                    f'{previous_quantity} cylinder(s) '
                    'has been automatically selected.'
                )

        else:

            reorder_message = (
                'No matching previous delivered order was found. '
                'Please select your required quantity.'
            )

    initial_quantity = min(
        initial_quantity,
        product.stock_quantity
    )

    initial_total = product.price * initial_quantity

    return render(request, 'products/place_order.html', {
        'product': product,
        'saved_address': get_saved_address(request.user),
        'smart_reorder': smart_reorder,
        'initial_quantity': initial_quantity,
        'previous_quantity': previous_quantity,
        'initial_total': initial_total,
        'reorder_message': reorder_message,
    })


# =====================================================
# 4. VIEW SHOPPING CART
# =====================================================

@login_required
def view_cart(request):

    cart = request.session.get('cart', {})
    cart_items = []
    cart_total = Decimal('0.00')

    for product_id, quantity in cart.items():

        product = Product.objects.filter(
            id=product_id
        ).first()

        if product:

            quantity = int(quantity)
            subtotal = product.price * quantity
            cart_total += subtotal

            cart_items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal,
            })

    return render(request, 'products/cart.html', {
        'cart_items': cart_items,
        'cart_total': cart_total,
        'saved_address': get_saved_address(request.user)
    })


# =====================================================
# 5. UPDATE CART ITEM
# =====================================================

@login_required
def update_cart_item(request, product_id):

    if request.method == 'POST':

        try:
            quantity = int(request.POST.get('quantity', 1))
        except (ValueError, TypeError):
            messages.error(request, 'Invalid quantity.')
            return redirect('view_cart')

        product = Product.objects.filter(
            id=product_id,
            availability=True
        ).first()

        if product:

            if product.stock_quantity <= 0:
                messages.error(
                    request,
                    'This product is out of stock.'
                )
                return redirect('view_cart')

            if quantity < 1:
                quantity = 1

            if quantity > product.stock_quantity:
                quantity = product.stock_quantity

            cart = request.session.get('cart', {})
            cart[str(product_id)] = quantity

            request.session['cart'] = cart
            request.session.modified = True

    return redirect('view_cart')


# =====================================================
# 6. REMOVE CART ITEM
# =====================================================

@login_required
def remove_cart_item(request, product_id):

    cart = request.session.get('cart', {})
    product_id_str = str(product_id)

    if product_id_str in cart:
        del cart[product_id_str]

    request.session['cart'] = cart
    request.session.modified = True

    return redirect('view_cart')


# =====================================================
# 7. CHECKOUT SHOPPING CART
# =====================================================

@login_required
def checkout_cart(request):

    cart = request.session.get('cart', {})

    if not cart:
        return redirect('view_cart')

    if request.method != 'POST':
        return redirect('view_cart')

    delivery_address = request.POST.get(
        'delivery_address', ''
    ).strip()

    payment_method = request.POST.get(
        'payment_method', 'COD'
    )

    if not delivery_address:
        delivery_address = get_saved_address(request.user)

    if not delivery_address:
        messages.error(request, 'Please enter a delivery address.')
        return redirect('view_cart')

    # Allow only supported payment methods
    if payment_method not in ('COD', 'ONLINE_BANKING'):
        messages.error(request, 'Unsupported payment method.')
        return redirect('view_cart')

    # Billplz requires a customer email address
    if payment_method == 'ONLINE_BANKING' and not request.user.email.strip():
        messages.error(
            request,
            'Please update your email address before using online payment.'
        )
        return redirect('view_cart')

    # All new orders begin with pending payment
    payment_status = 'PENDING'

    with transaction.atomic():

        cart_items = []
        cart_total = Decimal('0.00')

        # Lock products in a consistent order
        for product_id, quantity in sorted(cart.items()):

            product = (
                Product.objects
                .select_for_update()
                .filter(id=product_id)
                .first()
            )

            if product is None:
                messages.error(
                    request,
                    'A product in your cart no longer exists.'
                )
                return redirect('view_cart')

            try:
                quantity = int(quantity)
            except (ValueError, TypeError):
                messages.error(request, 'Invalid cart quantity.')
                return redirect('view_cart')

            if (
                not product.availability
                or quantity < 1
                or quantity > product.stock_quantity
                or product.price <= 0
            ):
                messages.error(
                    request,
                    f'{product.cylinder_type} is unavailable '
                    'or has insufficient stock.'
                )
                return redirect('view_cart')

            subtotal = product.price * quantity
            cart_total += subtotal

            cart_items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal,
            })

        if not cart_items or cart_total <= 0:
            messages.error(request, 'Your cart is invalid or empty.')
            return redirect('view_cart')

        # Create customer order
        order = Order.objects.create(
            customer=request.user,
            delivery_address=delivery_address,
            current_status='RECEIVED',
            total_amount=cart_total,
            payment_method=payment_method,
            payment_status=payment_status
        )

        # Create order items and deduct inventory
        for item in cart_items:

            OrderItem.objects.create(
                order=order,
                product=item['product'],
                quantity=item['quantity'],
                subtotal=item['subtotal']
            )

            product = item['product']
            product.stock_quantity -= item['quantity']
            product.save(update_fields=['stock_quantity'])

        # Create order status history
        OrderStatusHistory.objects.create(
            order=order,
            status_name='RECEIVED',
            remarks='Order received from customer cart.'
        )

    # Clear cart only after successful database transaction
    request.session['cart'] = {}
    request.session.modified = True

    # Inform customer that online payment is required
    if payment_method == 'ONLINE_BANKING':
        messages.info(
            request,
            'Your order has been created. '
            'Please complete your payment using Billplz.'
        )

    return redirect('order_receipt', order_id=order.id)
