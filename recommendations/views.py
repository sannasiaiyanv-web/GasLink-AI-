import re
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.clickjacking import xframe_options_sameorigin
from orders.models import Order, OrderStatusHistory
from products.models import Product
from .llm_service import generate_llm_reply
from .refill_engine import build_refill_prediction
from .safety_service import get_safety_reply

# =====================================================
# 1. LPG REFILL PREDICTION ENGINE

# =====================================================

def calculate_refill_recommendation(customer):
    """Preserve the existing view API while using the improved engine."""
    recommendation, _evidence = build_refill_prediction(customer)
    return recommendation

# =====================================================
# 2. LOCAL FALLBACK CHATBOT

# =====================================================

def build_refill_agent_reply(customer, user_message):
    message = user_message.lower().strip()
    recommendation = calculate_refill_recommendation(customer)
    active_orders = Order.objects.filter(
        customer=customer,
        current_status__in=[
            "RECEIVED",
            "PROCESSING",
            "OUT_FOR_DELIVERY"
        ]
    ).count()
    if any(phrase in message for phrase in [
        "active order",
        "order status",
        "track my order",
        "tracking"
    ]):
        return (
            f"You currently have {active_orders} active order(s). "
            "Please visit Track Order for your latest order progress."
        )
    if recommendation is None:
        return (
            "I do not have enough delivered-order history "
            "to estimate your next LPG refill date. "
            "I need at least two distinct dated delivered-order events "
            "to calculate a typical reorder interval."
        )
    today = timezone.localdate()
    days_remaining = (
        recommendation.predicted_date - today
    ).days
    predicted_date = recommendation.predicted_date.strftime(
        "%d %B %Y"
    )
    if days_remaining < 0:
        urgency = (
            "The estimated refill date has passed. "
            "Please check your remaining LPG level."
        )
    elif days_remaining == 0:
        urgency = "Your estimated refill date is today."
    elif days_remaining <= 7:
        urgency = (
            f"Your refill may be needed soon, "
            f"in approximately {days_remaining} days."
        )
    else:
        urgency = (
            f"Your estimated refill date is "
            f"{days_remaining} days away."
        )
    if any(phrase in message for phrase in [
        "how many days",
        "days left",
        "remaining"
    ]):
        if days_remaining > 0:
            return (
                f"You have approximately {days_remaining} days "
                "until your estimated LPG refill date."
            )
        return urgency
    if any(phrase in message for phrase in [
        "should i order",
        "order now",
        "urgent"
    ]):
        if days_remaining <= 7:
            return (
                f"Your estimated refill date is {predicted_date}. "
                "Consider checking your LPG level and "
                "preparing your next order."
            )
        return (
            f"Your estimated refill date is {predicted_date}. "
            "It may not be urgent yet, but please check "
            "your actual LPG level before deciding."
        )
    if any(phrase in message for phrase in [
        "average",
        "interval",
        "usage pattern"
    ]):
        return (
            "Your estimated interval between LPG orders is "
            f"{recommendation.average_interval_days} days. "
            "The estimate is based on available delivered-order "
            "history and may change as more data becomes available."
        )
    return (
        f"Your next LPG refill is estimated for {predicted_date}. "
        f"{urgency} This is an estimate based on your "
        "available order history, not a guarantee."
    )

# =====================================================
# 3. REFILL RECOMMENDATION PAGE

# =====================================================

@login_required

def refill_recommendation_page(request):
    recommendation, refill_evidence = build_refill_prediction(request.user)
    days_remaining = None
    refill_status = "No recommendation yet"
    if recommendation:
        days_remaining = (
            recommendation.predicted_date - timezone.localdate()
        ).days
        if days_remaining < 0:
            refill_status = "Refill may be needed now"
        elif days_remaining == 0:
            refill_status = "Refill recommended today"
        elif days_remaining <= 7:
            refill_status = "Refill coming soon"
        else:
            refill_status = "Refill is not urgent yet"
    return render(
        request,
        "recommendations/refill.html",
        {
            "recommendation": recommendation,
            "days_remaining": days_remaining,
            "refill_status": refill_status,
            "refill_evidence": refill_evidence,
        }
    )

# =====================================================
# 4. VERIFIED LPG PRODUCT ASSISTANT

# =====================================================

def get_verified_product_reply(user_message):
    """
    Answer product and inventory questions using
    real PostgreSQL records instead of AI guesses.
    """
    message = user_message.lower().strip()
    product_keywords = (
        "cylinder",
        "cylinders",
        "product",
        "products",
        "stock",
        "inventory",
        "catalog",
        "catalogue",
        "price",
        "prices",
        "silinder",
        "tong gas",
        "stok",
        "harga",
    )
    question_keywords = (
        "available",
        "availability",
        "have",
        "do you",
        "what",
        "which",
        "show",
        "list",
        "stock",
        "inventory",
        "price",
        "prices",
        "how much",
        "cost",
        "sell",
        "offer",
        "buy",
        "purchase",
        "out of stock",
        "unavailable",
        "berapa",
        "ada",
        "harga",
        "stok",
        "senarai",
    )
    # Support size-specific questions such as "How much is 14kg?"
    has_cylinder_size = bool(
        re.search(
            r"\b\d+(?:\.\d+)?\s*kg\b",
            message
        )
    )
    is_product_question = (
        any(word in message for word in product_keywords)
        or has_cylinder_size
    )
    is_information_request = any(
        word in message
        for word in question_keywords
    )
    if not (
        is_product_question
        and is_information_request
    ):
        return None
    # Avoid mistaking questions about an order total
    # for questions about the product catalog.
    if "order" in message and not (
        has_cylinder_size
        or any(word in message for word in [
            "cylinder",
            "product",
            "stock",
            "inventory",
            "catalog",
            "catalogue",
        ])
    ):
        return None
    # Always read current inventory from PostgreSQL.
    products = list(
        Product.objects.all().order_by("id")
    )
    if not products:
        return (
            "There are currently no LPG products listed "
            "in the GasLink AI catalog. "
            "Please check the Products page for updates."
        )
    # Check whether the customer mentioned a specific size.
    requested_size = re.search(
        r"\b(\d+(?:\.\d+)?)\s*kg\b",
        message
    )
    if requested_size:
        size = requested_size.group(1)
        products = [
            product
            for product in products
            if re.search(
                rf"(?<!\d){re.escape(size)}\s*kg\b",
                product.cylinder_type,
                re.IGNORECASE
            )
        ]
        if not products:
            return (
                f"I couldn't find a {size}kg LPG cylinder "
                "in the current GasLink AI product catalog. "
                "Please check the Products page."
            )
    # Recognize questions about unavailable products.
    wants_unavailable = any(
        phrase in message
        for phrase in [
            "out of stock",
            "unavailable",
            "not available",
            "habis stok",
            "tiada stok"
        ]
    )
    if wants_unavailable:
        selected_products = [
            product
            for product in products
            if (
                not product.availability
                or product.stock_quantity == 0
            )
        ]
        if not selected_products:
            return (
                "There are currently no products marked "
                "out of stock in the selected catalog. "
                "Please check the Products page for updates."
            )
        heading = (
            "These LPG cylinders are currently "
            "unavailable in GasLink AI:"
        )
    else:
        # A product is available only when both conditions
        # are satisfied.
        selected_products = [
            product
            for product in products
            if (
                product.availability
                and product.stock_quantity > 0
            )
        ]
        if not selected_products:
            return (
                "There are currently no LPG cylinders "
                "available for ordering in GasLink AI. "
                "Please check the Products page for updates."
            )
        heading = (
            "These LPG cylinders are currently "
            "available in GasLink AI:"
        )
    # Build short, natural customer service responses.
    asks_price = any(
        word in message
        for word in [
            "price", "prices", "how much",
            "cost", "harga"
        ]
    )
    asks_stock = any(
        word in message
        for word in [
            "stock", "available", "availability",
            "have", "stok", "ada"
        ]
    )
    # Customer asks about a particular cylinder.
    if requested_size and len(selected_products) == 1:
        product = selected_products[0]
        name = product.cylinder_type
        price = f"RM{product.price:.2f}"
        quantity = product.stock_quantity
        if wants_unavailable:
            return f"The {name} is currently unavailable."
        if asks_price and asks_stock:
            return (
                f"The {name} costs {price}, "
                f"with {quantity} units currently in stock."
            )
        if asks_price:
            return f"A {name} costs {price}."
        if asks_stock:
            return (
                f"Yes, the {name} is available. "
                f"We currently have {quantity} units in stock."
            )
        return f"The {name} is available for {price}."
    # Customer asks which products are unavailable.
    if wants_unavailable:
        names = ", ".join(
            product.cylinder_type
            for product in selected_products
        )
        return f"Currently unavailable: {names}."
    # Customer asks about the product range.
    lines = ["Our available LPG cylinders:"]
    for product in selected_products:
        name = product.cylinder_type
        price = f"RM{product.price:.2f}"
        quantity = product.stock_quantity
        if asks_price and asks_stock:
            lines.append(
                f"{name}: {price} ({quantity} in stock)"
            )
        elif asks_price:
            lines.append(f"{name}: {price}")
        elif asks_stock:
            lines.append(
                f"{name}: {quantity} in stock"
            )
        else:
            lines.append(name)
    return "\n".join(lines)

# =====================================================
# 5. VERIFIED REFILL CHAT RESPONSES
# =====================================================

def get_refill_chat_reply(user_message, recommendation, evidence,
                          active_orders=0, chat_history=None):
    """Answer dates and calculation questions from the prediction engine.

    Returns None for unrelated requests so Groq handles normal conversation.
    Never interprets reorder timing as a measurement of LPG remaining.
    """
    message = " ".join(user_message.lower().split())

    # Questions about the next refill / when to reorder.
    refill_topic = bool(re.search(
        r"\b(?:refill|re[- ]?order|replenish|next (?:lpg|gas) cylinder)\b",
        message,
    ))
    timing_request = bool(re.search(
        r"\b(?:when|how many days|how soon|should i|next|date|time|due)\b",
        message,
    ))
    wants_refill_date = refill_topic and timing_request

    # Questions such as 'How did you calculate that date?' following
    # a discussion about refill estimates, with or without a saved date.
    wants_method = bool(re.search(
        r"\bhow (?:did|do|does|was|is) (?:you |we |it |that |this |the )?"
        r"(?:calculate|calculated|estimate|estimated|predict|predicted|work out)\b"
        r"|\b(?:explain|show) (?:me )?(?:the |your |that )?"
        r"(?:refill |prediction )?(?:calculation|method|estimate)\b"
        r"|\bwhere (?:did|does) (?:that|the|this) date come from\b"
        r"|\bhow (?:is|was) (?:the |my |your )?refill "
        r"(?:date |prediction |estimate )?(?:calculated|estimated|predicted)\b",
        message,
    ))

    recent = (chat_history if isinstance(chat_history, list) else [])[-6:]
    previous_text = " ".join(
        item.get("message", "") for item in recent
        if isinstance(item, dict) and isinstance(item.get("message"), str)
    ).lower()
    prior_refill_context = bool(re.search(
        r"\b(?:refill|re[- ]?order|refill estimate|refill prediction)\b",
        previous_text,
    ))

    # Do not treat order-status, payment or delivery-date enquiries as
    # refill calculation follow-ups, even if refill was mentioned earlier.
    other_order_date = bool(re.search(
        r"\b(?:order\s*#?\s*\d+|payment|shipping|tracking|"
        r"delivery date|placed date)\b", message,
    ))
    if wants_method and other_order_date and not refill_topic:
        return None
    if wants_method and not refill_topic and not prior_refill_context:
        return None
    if not (wants_refill_date or wants_method):
        return None

    evidence = evidence if isinstance(evidence, dict) else {}

    if recommendation is None:
        if wants_method:
            return (
                "I estimate refill dates from the gaps between your past "
                "orders marked Delivered. I need at least two distinct dated "
                "events to calculate a typical interval. Your account doesn't "
                "have enough history yet, so no refill date has been calculated."
            )
        return (
            "I can't estimate your next refill date yet because there aren't "
            "at least two distinct dated delivered-order events in your "
            "history. Please check your remaining LPG before reordering."
        )

    date_text = recommendation.predicted_date.strftime("%d %B %Y")
    interval = recommendation.average_interval_days
    method = evidence.get("method")
    if method == "recorded_delivery_status_dates":
        source = "recorded delivery-status dates"
    elif method == "order_dates_of_delivered_orders":
        source = "order dates for orders marked Delivered (not confirmed delivery dates)"
    else:
        source = "dated delivered-order records"

    if wants_method:
        return (
            f"I compared your {source} and took the median of up to six "
            f"recent gaps. That gives an estimated {interval}-day reorder "
            f"interval and a projected date of {date_text}. "
            "It doesn't measure how much LPG is left."
        )

    if recommendation.predicted_date < timezone.localdate():
        reply = (
            f"Your estimated refill date was {date_text}, based on your "
            f"usual {interval}-day reorder interval. That date has passed, "
            "so check your actual LPG level before ordering."
        )
    else:
        reply = (
            f"Based on your past orders, your next refill is estimated "
            f"around {date_text}. This uses your typical {interval}-day "
            "reorder interval, not a gas-level reading."
        )

    if active_orders:
        reply += " You already have an active order; check its status before reordering."
    return reply


# =====================================================
# 6. CONVERSATIONAL CUSTOMER CHATBOT
# =====================================================

@xframe_options_sameorigin
@login_required
def ai_assistant_page(request):
    session_key = f"ai_refill_chat_{request.user.pk}"
    context_key = f"ai_last_order_{request.user.pk}"
    chat_history = request.session.get(session_key, [])

    if not isinstance(chat_history, list) or not chat_history:
        chat_history = [{
            "sender": "agent",
            "message": "Welcome to GasLink. How may we assist you today?",
        }]

    if request.method == "POST":
        if request.POST.get("action") == "clear":
            request.session[session_key] = []
            request.session.pop(context_key, None)
            request.session.modified = True
            return redirect("ai_assistant")

        user_message = request.POST.get("message", "").strip()
        if not user_message:
            return redirect("ai_assistant")
        if len(user_message) > 500:
            return render(request, "recommendations/ai_assistant.html", {
                "chat_history": chat_history,
                "chat_error": "Please keep your message under 500 characters.",
            })

        # Answer urgent leaks and routine safety tips locally and promptly.
        # This avoids long, speculative model-generated safety responses.
        safety_reply = get_safety_reply(user_message, urgent_only=False)
        if safety_reply is not None:
            chat_history.extend([
                {"sender": "customer", "message": user_message},
                {"sender": "agent", "message": safety_reply},
            ])
            request.session[session_key] = chat_history[-12:]
            request.session.modified = True
            return redirect("ai_assistant")

        # Always retrieve fresh business information. Groq receives the
        # facts and conversation; Django retains control of database access.
        products = list(Product.objects.order_by("id")[:100])
        product_catalog = [{
            "product_id": product.id,
            "cylinder_type": product.cylinder_type,
            "price_rm": str(product.price),
            "stock_quantity": product.stock_quantity,
            "available_for_order": product.availability and product.stock_quantity > 0,
        } for product in products]
        catalog_complete = not Product.objects.filter(id__gt=products[-1].id).exists() if products else True

        recommendation, refill_evidence = build_refill_prediction(request.user)
        active_orders = Order.objects.filter(
            customer=request.user,
            current_status__in=["RECEIVED", "PROCESSING", "OUT_FOR_DELIVERY"],
        ).count()
        latest_order = Order.objects.filter(customer=request.user).order_by(
            "-order_date", "-id"
        ).first()

        # Guaranteed, database-grounded refill timing and explanation.
        # Preserve chat/session history for follow-up questions.
        refill_reply = get_refill_chat_reply(
            user_message, recommendation, refill_evidence,
            active_orders=active_orders, chat_history=chat_history,
        )
        if refill_reply is not None:
            chat_history.extend([
                {"sender": "customer", "message": user_message},
                {"sender": "agent", "message": refill_reply},
            ])
            request.session[session_key] = chat_history[-12:]
            request.session.modified = True
            return redirect("ai_assistant")

        # Explicit order lookup; short order-related follow-ups may refer
        # to the last order number discussed. Each lookup remains scoped
        # to the currently authenticated customer.
        order_match = re.search(
            r"\border\s*(?:number|no\.?|id)?\s*#?\s*(\d+)\b",
            user_message, re.IGNORECASE,
        ) or re.search(r"(?<!\w)#(\d+)\b", user_message)

        requested_order_number = order_match.group(1) if order_match else None
        product_topic = bool(re.search(
            r"\b(?:cylinder|product|stock|price|\d+(?:\.\d+)?\s*kg|inventory|catalog|harga|stok)\b",
            user_message, re.IGNORECASE,
        ))
        order_followup = bool(re.search(
            r"\b(?:order|delivery|delivered|shipping|shipped|payment|paid|status|tracking|"
            r"processed|processing|received|update|placed|arrive|cancel)\b",
            user_message, re.IGNORECASE,
        ))
        if requested_order_number is None and order_followup and not product_topic:
            saved = request.session.get(context_key)
            if isinstance(saved, int) and saved > 0:
                requested_order_number = str(saved)

        requested_order_context = None
        if requested_order_number is not None:
            valid_id = (
                len(requested_order_number) <= 18
                and int(requested_order_number) > 0
            )
            order_id = int(requested_order_number) if valid_id else None
            requested_order = (
                Order.objects.filter(pk=order_id, customer=request.user).first()
                if valid_id else None
            )
            if requested_order:
                request.session[context_key] = requested_order.id
                requested_order_context = {
                    "requested_order_id": requested_order.id,
                    "found": True,
                    "order_id": requested_order.id,
                    "status": requested_order.get_current_status_display(),
                    "order_date": timezone.localtime(
                        requested_order.order_date
                    ).strftime("%d %B %Y"),
                    "total_amount_rm": str(requested_order.total_amount),
                    "payment_method": requested_order.get_payment_method_display(),
                    "payment_status": requested_order.get_payment_status_display(),
                }
                history = list(OrderStatusHistory.objects.filter(
                    order=requested_order
                ).order_by("-updated_at", "-id")[:10])
                labels = dict(Order.STATUS_CHOICES)
                requested_order_context["status_history"] = [{
                    "status": labels.get(entry.status_name, entry.status_name),
                    "updated_at": timezone.localtime(entry.updated_at).strftime(
                        "%d %B %Y, %I:%M %p"
                    ),
                    "remarks": entry.remarks[:250] if entry.remarks else None,
                } for entry in reversed(history)]
            else:
                request.session.pop(context_key, None)
                requested_order_context = {
                    "requested_order_id": requested_order_number[:18],
                    "found": False,
                }

        if requested_order_context is not None and not requested_order_context["found"]:
            # Never ask the model to guess an inaccessible order's data.
            agent_reply = (
                f"I couldn't find order #{requested_order_context['requested_order_id']} "
                "in your account. Please check the order number."
            )
        else:
            agent_reply = generate_llm_reply(
                user_message=user_message,
                recommendation=recommendation,
                active_orders=active_orders,
                chat_history=chat_history,
                latest_order=latest_order,
                requested_order_context=requested_order_context,
                product_catalog=product_catalog,
                catalog_complete=catalog_complete,
                refill_evidence=refill_evidence,
            )

        if not agent_reply:
            # No model response: answer facts safely using Django, not guesses.
            agent_reply = get_safety_reply(user_message)
            if agent_reply is None:
                agent_reply = get_verified_product_reply(user_message)
            if agent_reply is None and requested_order_context and requested_order_context["found"]:
                agent_reply = (
                    f"Order #{requested_order_context['order_id']} is currently "
                    f"{requested_order_context['status']}."
                )
            if agent_reply is None and re.search(r"\b(?:latest|recent|last)\s+order\b", user_message, re.IGNORECASE):
                agent_reply = (
                    f"Your latest order, #{latest_order.id}, is currently "
                    f"{latest_order.get_current_status_display()}."
                    if latest_order else "You don't have any orders yet."
                )
            if agent_reply is None and re.search(
                r"\b(?:refill|estimate|prediction|next cylinder|usage pattern)\b",
                user_message, re.IGNORECASE,
            ):
                agent_reply = (
                    get_refill_chat_reply(
                        user_message, recommendation, refill_evidence,
                        active_orders=active_orders, chat_history=chat_history,
                    ) or build_refill_agent_reply(request.user, user_message)
                )
            if agent_reply is None and re.search(r"\bactive orders?\b", user_message, re.IGNORECASE):
                agent_reply = f"You currently have {active_orders} active orders."
            if agent_reply is None:
                agent_reply = (
                    "I'm having trouble connecting right now. "
                    "Please try again shortly."
                )

        chat_history.extend([
            {"sender": "customer", "message": user_message},
            {"sender": "agent", "message": agent_reply},
        ])
        request.session[session_key] = chat_history[-12:]
        request.session.modified = True
        return redirect("ai_assistant")

    return render(request, "recommendations/ai_assistant.html", {
        "chat_history": chat_history,
    })
