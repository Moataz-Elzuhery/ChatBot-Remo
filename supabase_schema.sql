-- ============================================================================
-- RemasLand Chatbot (Remo) — Supabase PostgreSQL Schema
-- انسخ هذا الملف وشغّله مرة واحدة في Supabase -> SQL Editor
-- ============================================================================

-- 1) جدول المنيو والمنتجات (بنفس أعمدة menu.xlsx عشان تقدر تضيف وتعدّل بسهولة)
CREATE TABLE IF NOT EXISTS public.menu_items (
    id BIGSERIAL PRIMARY KEY,
    sku TEXT NOT NULL DEFAULT '',
    group_name TEXT NOT NULL DEFAULT '',
    section TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    price DOUBLE PRECISION NOT NULL,
    old_price DOUBLE PRECISION NOT NULL,
    available BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT menu_items_name_price_unique UNIQUE (name, price)
);

CREATE INDEX IF NOT EXISTS idx_menu_items_available ON public.menu_items (available);
CREATE INDEX IF NOT EXISTS idx_menu_items_group ON public.menu_items (group_name);

-- 2) جدول جلسات العملاء (Customer Session Management — يفضل بعد إعادة تشغيل السيرفر)
CREATE TABLE IF NOT EXISTS public.chat_sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'app',
    last_items JSONB NOT NULL DEFAULT '[]'::jsonb,
    unclear_count INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_active
    ON public.chat_sessions (user_id, is_active, updated_at DESC);

-- 3) جدول سجل المحادثات والذاكرة (Postgres Chat Memory & History + Feedback)
CREATE TABLE IF NOT EXISTS public.chat_messages (
    id BIGSERIAL PRIMARY KEY,
    message_id TEXT,
    session_id TEXT NOT NULL REFERENCES public.chat_sessions(session_id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'app',
    role TEXT NOT NULL CHECK (role IN ('user', 'bot')),
    message TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    rating SMALLINT NOT NULL DEFAULT 0,
    feedback_comment TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ترقية الجدول القديم قبل إنشاء Index
ALTER TABLE public.chat_messages ADD COLUMN IF NOT EXISTS message_id TEXT;
ALTER TABLE public.chat_messages ADD COLUMN IF NOT EXISTS rating SMALLINT NOT NULL DEFAULT 0;
ALTER TABLE public.chat_messages ADD COLUMN IF NOT EXISTS feedback_comment TEXT NOT NULL DEFAULT '';

-- إنشاء Index بعد التأكد من وجود الأعمدة
CREATE INDEX IF NOT EXISTS idx_chat_messages_session
    ON public.chat_messages (session_id, id DESC);

CREATE INDEX IF NOT EXISTS idx_chat_messages_user
    ON public.chat_messages (user_id, id DESC);

CREATE INDEX IF NOT EXISTS idx_chat_messages_msgid
    ON public.chat_messages (message_id);


-- تصاريح service_role (لازم تتنفذ عشان Flask يقدر يقرا ويكتب بأمان مع تفعيل RLS)
GRANT USAGE ON SCHEMA public TO service_role;
GRANT ALL PRIVILEGES ON TABLE public.menu_items, public.chat_sessions, public.chat_messages TO service_role;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO service_role;

-- تفعيل Row Level Security (الـ Service Role Key من Flask بيتجاوزها، والـ anon key مايشوفش بيانات العملاء)
ALTER TABLE public.menu_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_messages ENABLE ROW LEVEL SECURITY;

GRANT USAGE ON SCHEMA public TO service_role;
GRANT ALL PRIVILEGES ON TABLE public.menu_items, public.chat_sessions, public.chat_messages TO service_role;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO service_role;
