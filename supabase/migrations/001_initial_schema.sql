-- UPI Spend Copilot - Complete Supabase PostgreSQL Schema & Row Level Security
-- Includes all 13 relational tables, indexes, triggers, and strict user-level RLS policies.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Helper trigger function for updated_at timestamps
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. profiles
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL DEFAULT '',
    phone_hint TEXT DEFAULT '',
    monthly_income_target NUMERIC(14, 2) DEFAULT 0,
    currency TEXT NOT NULL DEFAULT 'INR',
    avatar_initials TEXT DEFAULT 'UP',
    onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2. categories (system defaults + user custom/learned mappings)
CREATE TABLE IF NOT EXISTS public.categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#193B32',
    icon TEXT NOT NULL DEFAULT 'tag',
    is_income BOOLEAN NOT NULL DEFAULT FALSE,
    is_system BOOLEAN NOT NULL DEFAULT FALSE,
    keywords JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, slug)
);

CREATE INDEX IF NOT EXISTS idx_categories_user_id ON public.categories(user_id);

-- 3. transactions
CREATE TABLE IF NOT EXISTS public.transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    txn_date DATE NOT NULL,
    txn_timestamp TIMESTAMPTZ,
    description TEXT NOT NULL,
    raw_description TEXT NOT NULL DEFAULT '',
    merchant TEXT NOT NULL DEFAULT 'Unknown Merchant',
    merchant_normalized TEXT NOT NULL DEFAULT 'unknown',
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0),
    txn_type TEXT NOT NULL CHECK (txn_type IN ('debit', 'credit')),
    category TEXT NOT NULL DEFAULT 'Other',
    category_id UUID REFERENCES public.categories(id) ON DELETE SET NULL,
    payment_mode TEXT NOT NULL DEFAULT 'UPI',
    upi_ref TEXT DEFAULT '',
    confidence_score NUMERIC(4, 3) NOT NULL DEFAULT 1.000,
    needs_review BOOLEAN NOT NULL DEFAULT FALSE,
    is_potential_duplicate BOOLEAN NOT NULL DEFAULT FALSE,
    duplicate_of UUID REFERENCES public.transactions(id) ON DELETE SET NULL,
    is_recurring BOOLEAN NOT NULL DEFAULT FALSE,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    anomaly_reason TEXT DEFAULT '',
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('csv', 'manual', 'demo')),
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT DEFAULT '',
    import_batch_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_transactions_user_date ON public.transactions(user_id, txn_date DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_user_category ON public.transactions(user_id, category);
CREATE INDEX IF NOT EXISTS idx_transactions_user_merchant ON public.transactions(user_id, merchant_normalized);
CREATE INDEX IF NOT EXISTS idx_transactions_user_demo ON public.transactions(user_id, is_demo);

CREATE TRIGGER trg_transactions_updated_at
    BEFORE UPDATE ON public.transactions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4. budgets
CREATE TABLE IF NOT EXISTS public.budgets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    monthly_limit NUMERIC(14, 2) NOT NULL CHECK (monthly_limit > 0),
    alert_threshold_pct INTEGER NOT NULL DEFAULT 80 CHECK (alert_threshold_pct BETWEEN 10 AND 100),
    month_key TEXT NOT NULL DEFAULT 'default', -- 'default' or 'YYYY-MM'
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, category, month_key, is_demo)
);

CREATE INDEX IF NOT EXISTS idx_budgets_user ON public.budgets(user_id, is_demo);

CREATE TRIGGER trg_budgets_updated_at
    BEFORE UPDATE ON public.budgets
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 5. recurring_payments
CREATE TABLE IF NOT EXISTS public.recurring_payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    merchant TEXT NOT NULL,
    merchant_normalized TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Subscriptions',
    expected_amount NUMERIC(14, 2) NOT NULL CHECK (expected_amount >= 0),
    frequency TEXT NOT NULL CHECK (frequency IN ('weekly', 'biweekly', 'monthly', 'quarterly', 'yearly')),
    last_payment_date DATE NOT NULL,
    estimated_next_date DATE NOT NULL,
    confidence NUMERIC(4, 3) NOT NULL DEFAULT 0.750,
    status TEXT NOT NULL DEFAULT 'detected' CHECK (status IN ('detected', 'confirmed', 'dismissed')),
    occurrence_count INTEGER NOT NULL DEFAULT 2,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, merchant_normalized, is_demo)
);

CREATE INDEX IF NOT EXISTS idx_recurring_user ON public.recurring_payments(user_id, status, is_demo);

CREATE TRIGGER trg_recurring_updated_at
    BEFORE UPDATE ON public.recurring_payments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6. alerts
CREATE TABLE IF NOT EXISTS public.alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    alert_type TEXT NOT NULL CHECK (
        alert_type IN (
            'budget_approaching',
            'budget_exceeded',
            'unusual_spending',
            'potential_duplicate',
            'upcoming_recurring',
            'monthly_report',
            'spending_change'
        )
    ),
    severity TEXT NOT NULL DEFAULT 'medium' CHECK (severity IN ('low', 'medium', 'high')),
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    historical_comparison TEXT DEFAULT '',
    recommended_action TEXT DEFAULT '',
    related_transaction_id UUID REFERENCES public.transactions(id) ON DELETE SET NULL,
    related_category TEXT DEFAULT '',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_alerts_user_read ON public.alerts(user_id, is_read, created_at DESC);

-- 7. financial_insights
CREATE TABLE IF NOT EXISTS public.financial_insights (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    insight_type TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    metric_value NUMERIC(14, 2),
    delta_pct NUMERIC(8, 2),
    period_label TEXT NOT NULL DEFAULT 'this_month',
    severity TEXT NOT NULL DEFAULT 'info' CHECK (severity IN ('info', 'positive', 'warning', 'critical')),
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_insights_user ON public.financial_insights(user_id, created_at DESC);

-- 8. agent_logs
CREATE TABLE IF NOT EXISTS public.agent_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    session_id UUID,
    trace_id TEXT NOT NULL,
    step_order INTEGER NOT NULL DEFAULT 1,
    agent_name TEXT NOT NULL,
    task_received TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('started', 'completed', 'failed', 'skipped')),
    tools_used JSONB NOT NULL DEFAULT '[]'::jsonb,
    input_summary TEXT NOT NULL DEFAULT '',
    output_summary TEXT NOT NULL DEFAULT '',
    error_message TEXT DEFAULT '',
    duration_ms INTEGER NOT NULL DEFAULT 0,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_logs_user_time ON public.agent_logs(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_logs_trace ON public.agent_logs(trace_id, step_order);

-- 9. user_preferences (also stores financial memory & merchant categorisation corrections)
CREATE TABLE IF NOT EXISTS public.user_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID UNIQUE NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    budget_alert_pct INTEGER NOT NULL DEFAULT 80,
    anomaly_sensitivity TEXT NOT NULL DEFAULT 'balanced' CHECK (anomaly_sensitivity IN ('conservative', 'balanced', 'sensitive')),
    notify_budget_alerts BOOLEAN NOT NULL DEFAULT TRUE,
    notify_anomalies BOOLEAN NOT NULL DEFAULT TRUE,
    notify_recurring BOOLEAN NOT NULL DEFAULT TRUE,
    notify_monthly_reports BOOLEAN NOT NULL DEFAULT TRUE,
    preferred_categories JSONB NOT NULL DEFAULT '[]'::jsonb,
    merchant_category_overrides JSONB NOT NULL DEFAULT '{}'::jsonb,
    risk_notes TEXT DEFAULT '',
    llm_provider_preference TEXT NOT NULL DEFAULT 'auto' CHECK (llm_provider_preference IN ('auto', 'nvidia', 'groq')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_user_preferences_updated_at
    BEFORE UPDATE ON public.user_preferences
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 10. financial_goals
CREATE TABLE IF NOT EXISTS public.financial_goals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    target_amount NUMERIC(14, 2) NOT NULL CHECK (target_amount > 0),
    current_amount NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (current_amount >= 0),
    target_date DATE,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'paused')),
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_financial_goals_user ON public.financial_goals(user_id, is_demo);

CREATE TRIGGER trg_financial_goals_updated_at
    BEFORE UPDATE ON public.financial_goals
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 11. monthly_summaries (structured financial memory across months)
CREATE TABLE IF NOT EXISTS public.monthly_summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    month_key TEXT NOT NULL, -- 'YYYY-MM'
    total_income NUMERIC(14, 2) NOT NULL DEFAULT 0,
    total_expenses NUMERIC(14, 2) NOT NULL DEFAULT 0,
    net_savings NUMERIC(14, 2) NOT NULL DEFAULT 0,
    transaction_count INTEGER NOT NULL DEFAULT 0,
    category_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    exceeded_budgets JSONB NOT NULL DEFAULT '[]'::jsonb,
    health_score NUMERIC(5, 2),
    memory_notes TEXT DEFAULT '',
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, month_key, is_demo)
);

CREATE INDEX IF NOT EXISTS idx_monthly_summaries_user ON public.monthly_summaries(user_id, month_key DESC);

CREATE TRIGGER trg_monthly_summaries_updated_at
    BEFORE UPDATE ON public.monthly_summaries
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 12. chat_sessions
CREATE TABLE IF NOT EXISTS public.chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'Financial Copilot Session',
    date_scope TEXT NOT NULL DEFAULT 'this_month',
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_user ON public.chat_sessions(user_id, updated_at DESC);

CREATE TRIGGER trg_chat_sessions_updated_at
    BEFORE UPDATE ON public.chat_sessions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 13. chat_messages
CREATE TABLE IF NOT EXISTS public.chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES public.chat_sessions(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    structured_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    trace_id TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON public.chat_messages(session_id, created_at ASC);

-- ==========================================
-- ROW LEVEL SECURITY (RLS) POLICIES
-- ==========================================
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.budgets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.recurring_payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.financial_insights ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.financial_goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.monthly_summaries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_messages ENABLE ROW LEVEL SECURITY;

-- Profiles: id matches auth.uid()
CREATE POLICY "profiles_select_own" ON public.profiles FOR SELECT USING (auth.uid() = id);
CREATE POLICY "profiles_insert_own" ON public.profiles FOR INSERT WITH CHECK (auth.uid() = id);
CREATE POLICY "profiles_update_own" ON public.profiles FOR UPDATE USING (auth.uid() = id) WITH CHECK (auth.uid() = id);

-- Categories: readable if system category OR owned by user; writable only if owned by user
CREATE POLICY "categories_select_policy" ON public.categories FOR SELECT USING (is_system = TRUE OR auth.uid() = user_id);
CREATE POLICY "categories_insert_own" ON public.categories FOR INSERT WITH CHECK (auth.uid() = user_id AND is_system = FALSE);
CREATE POLICY "categories_update_own" ON public.categories FOR UPDATE USING (auth.uid() = user_id AND is_system = FALSE);
CREATE POLICY "categories_delete_own" ON public.categories FOR DELETE USING (auth.uid() = user_id AND is_system = FALSE);

-- Standard user_id ownership policies for all remaining tables
CREATE POLICY "transactions_own_all" ON public.transactions FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "budgets_own_all" ON public.budgets FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "recurring_own_all" ON public.recurring_payments FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "alerts_own_all" ON public.alerts FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "insights_own_all" ON public.financial_insights FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "agent_logs_own_all" ON public.agent_logs FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "preferences_own_all" ON public.user_preferences FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "goals_own_all" ON public.financial_goals FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "monthly_summaries_own_all" ON public.monthly_summaries FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "chat_sessions_own_all" ON public.chat_sessions FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "chat_messages_own_all" ON public.chat_messages FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Auto-create profile and preferences on Supabase Auth signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, email, full_name, avatar_initials)
    VALUES (
        NEW.id,
        COALESCE(NEW.email, ''),
        COALESCE(NEW.raw_user_meta_data->>'full_name', split_part(COALESCE(NEW.email, 'User'), '@', 1)),
        UPPER(LEFT(COALESCE(NEW.raw_user_meta_data->>'full_name', NEW.email, 'UP'), 2))
    )
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.user_preferences (user_id)
    VALUES (NEW.id)
    ON CONFLICT (user_id) DO NOTHING;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- Seed default categories
INSERT INTO public.categories (user_id, name, slug, color, icon, is_income, is_system)
VALUES
    (NULL, 'Food and Dining', 'food-and-dining', '#C56B4E', 'utensils', FALSE, TRUE),
    (NULL, 'Groceries', 'groceries', '#527C5A', 'shopping-basket', FALSE, TRUE),
    (NULL, 'Shopping', 'shopping', '#8F5B4A', 'shopping-bag', FALSE, TRUE),
    (NULL, 'Transportation', 'transportation', '#4A6B61', 'car', FALSE, TRUE),
    (NULL, 'Fuel', 'fuel', '#7D6E52', 'fuel', FALSE, TRUE),
    (NULL, 'Entertainment', 'entertainment', '#A66E5E', 'film', FALSE, TRUE),
    (NULL, 'Healthcare', 'healthcare', '#3E6E66', 'heart-pulse', FALSE, TRUE),
    (NULL, 'Education', 'education', '#495D70', 'graduation-cap', FALSE, TRUE),
    (NULL, 'Utilities', 'utilities', '#6C7A6B', 'zap', FALSE, TRUE),
    (NULL, 'Rent', 'rent', '#193B32', 'home', FALSE, TRUE),
    (NULL, 'Travel', 'travel', '#5C7682', 'plane', FALSE, TRUE),
    (NULL, 'Subscriptions', 'subscriptions', '#8C6D46', 'repeat', FALSE, TRUE),
    (NULL, 'Transfers', 'transfers', '#7F847D', 'arrow-left-right', FALSE, TRUE),
    (NULL, 'Income', 'income', '#527C5A', 'wallet', TRUE, TRUE),
    (NULL, 'Other', 'other', '#9B9A93', 'tag', FALSE, TRUE)
ON CONFLICT DO NOTHING;

-- Supabase Storage buckets for CSV statements and generated PDF reports (private per user)
INSERT INTO storage.buckets (id, name, public)
VALUES ('statements', 'statements', FALSE), ('reports', 'reports', FALSE)
ON CONFLICT (id) DO NOTHING;

CREATE POLICY "storage_statements_own" ON storage.objects
    FOR ALL USING (bucket_id = 'statements' AND auth.uid()::text = (storage.foldername(name))[1])
    WITH CHECK (bucket_id = 'statements' AND auth.uid()::text = (storage.foldername(name))[1]);

CREATE POLICY "storage_reports_own" ON storage.objects
    FOR ALL USING (bucket_id = 'reports' AND auth.uid()::text = (storage.foldername(name))[1])
    WITH CHECK (bucket_id = 'reports' AND auth.uid()::text = (storage.foldername(name))[1]);
