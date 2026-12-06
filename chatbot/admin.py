# شاشات مراجعة الأسئلة وإدارة قاعدة المعرفة (للمسؤول بس، بنفس باسورد الداشبورد).
# القاعدة الأساسية: مفيش إجابة بتدخل قاعدة المعرفة إلا لما المسؤول يعتمدها بإيده.
import hashlib
import hmac
import os

from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for

from chatbot.config import GEMINI_API_KEY, LOG_UNANSWERED, WHATSAPP_ENABLED
from chatbot.dashboard import CHANNELS, check_password
from chatbot.services import menu_search, store, suggester, supabase_client
from chatbot.services.kb_rules import PRICE_ERROR, contains_price

bp = Blueprint("admin", __name__)

STATUS_NAMES = {"open": "مفتوحة", "answered": "اتجاوبت", "ignored": "متجاهلة"}


def csrf_token():
    """رمز بيمنع أي موقع تاني من إنه يضغط أزرار الاعتماد بدالك."""
    key = os.getenv("DASHBOARD_PASSWORD", "").encode()
    return hmac.new(key, b"dashboard-csrf", hashlib.sha256).hexdigest()


@bp.before_request
def guard():
    """بيتنفذ قبل أي صفحة هنا: الباسورد، وبعدين رمز الحماية في الطلبات اللي بتغير حاجة."""
    denied = check_password()
    if denied:
        return denied
    if request.method == "POST" and not hmac.compare_digest(request.form.get("csrf", ""), csrf_token()):
        abort(400)


@bp.context_processor
def common():
    return {"csrf": csrf_token(), "msg": request.args.get("msg", "")}


def _form(*names):
    return [request.form.get(name, "").strip() for name in names]


def _back_to_question(cluster_id, msg):
    return redirect(url_for("admin.question", cid=cluster_id, msg=msg), code=303)


def _back_to_knowledge(msg):
    return redirect(url_for("admin.knowledge", msg=msg), code=303)


# ------------------------------------------------------------------
# مراجعة الأسئلة
# ------------------------------------------------------------------
KINDS = {"unanswered": "أسئلة معرفتش أجاوب عليها", "gemini": "ردود Gemini للمراجعة"}


@bp.route("/questions")
def questions():
    status = request.args.get("status", "open")
    if status not in STATUS_NAMES:
        status = "open"
    kind = request.args.get("kind", "unanswered")
    if kind not in KINDS:
        kind = "unanswered"
    return render_template("admin_questions.html", status=status, status_names=STATUS_NAMES, kind=kind, kinds=KINDS,
                           clusters=store.list_clusters(status, kind), counts=store.status_counts(kind))


@bp.route("/questions/<int:cid>")
def question(cid):
    cluster = store.get_cluster(cid)
    if cluster is None:
        abort(404)
    examples = store.cluster_examples(cid, 10)
    draft = store.get_draft(cid)
    # لو ده رد Gemini اللي اتبعت للعملاء، بنحطه كنقطة بداية للمراجعة (ومش معتمد لسه)
    from_gemini_reply = cluster["kind"] == "gemini" and draft is None and bool(cluster["sample_answer"])
    prefill = draft["answer"] if draft else (cluster["sample_answer"] if from_gemini_reply else "")
    return render_template("admin_question.html", cluster=cluster, examples=examples, draft=draft,
                           prefill=prefill, from_gemini_reply=from_gemini_reply,
                           channel_names=CHANNELS, status_names=STATUS_NAMES,
                           variants="\n".join(dict.fromkeys(e["text"] for e in examples)))


@bp.route("/questions/<int:cid>/suggest", methods=["POST"])
def suggest(cid):
    """زرار "اقترح إجابة": Gemini بيكتب مسودة بس، ومابتتعتمدش."""
    if store.get_cluster(cid) is None:
        abort(404)
    text, status = suggester.suggest(cid)
    if status == "ok":
        store.save_draft(cid, text, "gemini")
        return _back_to_question(cid, "تم اقتراح إجابة من Gemini. راجعها وعدلها قبل الاعتماد.")
    if status == "no_info":
        return _back_to_question(cid, "Gemini ملقاش معلومات كافية للإجابة. اكتب الإجابة بنفسك.")
    return _back_to_question(cid, "مقدرتش أوصل لـ Gemini دلوقتي. جرب بعد شوية أو اكتب الإجابة بنفسك.")


@bp.route("/questions/<int:cid>/save", methods=["POST"])
def save_draft(cid):
    if store.get_cluster(cid) is None:
        abort(404)
    (answer,) = _form("answer")
    if answer:
        store.save_draft(cid, answer, "manual")
    return _back_to_question(cid, "اتحفظت كمسودة (لسه مش معتمدة).")


@bp.route("/questions/<int:cid>/approve", methods=["POST"])
def approve(cid):
    if store.get_cluster(cid) is None:
        abort(404)
    question_text, variants, answer = _form("question", "variants", "answer")
    if not question_text or not answer:
        return _back_to_question(cid, "السؤال والإجابة لازم يتكتبوا.")
    if contains_price(answer):
        store.save_draft(cid, answer, "manual")      # منضيعش اللي اتكتب
        return _back_to_question(cid, PRICE_ERROR)
    store.approve_cluster(cid, question_text, variants, answer)
    return _back_to_knowledge("اتعتمدت الإجابة واتضافت لقاعدة المعرفة.")


@bp.route("/questions/<int:cid>/ignore", methods=["POST"])
def ignore(cid):
    store.set_cluster_status(cid, "ignored")
    return redirect(url_for("admin.questions", kind=(store.get_cluster(cid) or {}).get("kind", "unanswered"), msg="اتجاهل السؤال."), code=303)


@bp.route("/questions/<int:cid>/reopen", methods=["POST"])
def reopen(cid):
    store.set_cluster_status(cid, "open")
    return _back_to_question(cid, "اتفتح السؤال تاني للمراجعة.")


# ------------------------------------------------------------------
# قاعدة المعرفة (الإجابات المعتمدة)
# ------------------------------------------------------------------
@bp.route("/knowledge")
def knowledge():
    return render_template("admin_knowledge.html", entries=store.list_kb())


@bp.route("/knowledge/add", methods=["POST"])
def kb_add():
    question_text, variants, answer = _form("question", "variants", "answer")
    if not question_text or not answer:
        return _back_to_knowledge("السؤال والإجابة لازم يتكتبوا.")
    if contains_price(answer):
        return _back_to_knowledge(PRICE_ERROR)
    store.add_kb(question_text, variants, answer)
    return _back_to_knowledge("اتضافت الإجابة.")


@bp.route("/knowledge/<int:kid>/save", methods=["POST"])
def kb_save(kid):
    question_text, variants, answer = _form("question", "variants", "answer")
    if not question_text or not answer:
        return _back_to_knowledge("السؤال والإجابة لازم يتكتبوا.")
    if contains_price(answer):
        return _back_to_knowledge(PRICE_ERROR)
    store.update_kb(kid, question_text, variants, answer)
    return _back_to_knowledge("اتحفظ التعديل.")


@bp.route("/knowledge/<int:kid>/toggle", methods=["POST"])
def kb_toggle(kid):
    entry = next((e for e in store.list_kb() if e["id"] == kid), None)
    if entry is None:
        abort(404)
    store.set_kb_active(kid, not entry["active"])
    return _back_to_knowledge("اتفعلت الإجابة." if not entry["active"] else "اتعطلت الإجابة.")


@bp.route("/knowledge/<int:kid>/delete", methods=["POST"])
def kb_delete(kid):
    store.delete_kb(kid)
    return _back_to_knowledge("اتمسحت الإجابة.")


# ------------------------------------------------------------------
# حالة السيرفر (للمسؤول بس): بتقولك السيرفر بيخزن فين وبإعدادات إيه
# ------------------------------------------------------------------
@bp.route("/status")
def status():
    return jsonify({
        "db_path": str(store.DB_FILE),
        "kb_entries": len(store.list_kb()),
        "log_unanswered": LOG_UNANSWERED,
        "gemini_key_set": bool(GEMINI_API_KEY),
        "whatsapp_enabled": WHATSAPP_ENABLED,
        "supabase_enabled": supabase_client.is_enabled(),
        "pid": os.getpid(),
        "menu": menu_search.menu_info(),
    })


# ------------------------------------------------------------------
# المنيو: مصدره، وتحديث فوري
# ------------------------------------------------------------------
@bp.route("/menu")
def menu():
    return render_template("admin_menu.html", info=menu_search.menu_info())


@bp.route("/menu/refresh", methods=["POST"])
def menu_refresh():
    ok, message = menu_search.refresh_now()
    return redirect(url_for("admin.menu", msg=message), code=303)
