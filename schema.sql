-- =============================================================================
-- Nistula Unified Messaging Platform - PostgreSQL Schema
-- Database: PostgreSQL 15+
-- =============================================================================

-- =============================================================================
-- ENUMS
-- =============================================================================
CREATE TYPE source_channel AS ENUM (
    'whatsapp', 'booking_com', 'airbnb', 'instagram', 'direct'
);

CREATE TYPE query_type AS ENUM (
    'pre_sales_availability', 'pre_sales_pricing', 'post_sales_checkin', 
    'special_request', 'complaint', 'general_enquiry', 'unknown'
);

CREATE TYPE action_taken AS ENUM (
    'auto_send', 'agent_review', 'escalate'
);

CREATE TYPE sentiment AS ENUM (
    'positive', 'neutral', 'negative'
);

CREATE TYPE reservation_status AS ENUM (
    'enquiry', 'confirmed', 'checked_in', 'checked_out', 'cancelled'
);

CREATE TYPE message_direction AS ENUM (
    'inbound', 'outbound'
);

CREATE TYPE agent_action_type AS ENUM (
    'approved', 'edited', 'escalated', 'resolved'
);

-- =============================================================================
-- FUNCTIONS & TRIGGERS
-- =============================================================================

-- Automatically updates the updated_at timestamp on record modification
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Automatically logs changes for auditability
CREATE OR REPLACE FUNCTION audit_trigger_func()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_logs (table_name, record_id, action, old_data, new_data)
    VALUES (
        TG_TABLE_NAME, 
        COALESCE(NEW.id, OLD.id), 
        TG_OP, 
        row_to_json(OLD)::JSONB, 
        row_to_json(NEW)::JSONB
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- PROPERTIES
-- =============================================================================
CREATE TABLE properties (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_code TEXT NOT NULL UNIQUE,      -- e.g., 'villa-b1'
    name TEXT NOT NULL,                      -- e.g., 'Villa B1, Assagao'
    location TEXT NOT NULL,
    base_rate_inr NUMERIC(10,2),             -- Base price per night
    max_guests SMALLINT,                     -- Maximum allowed guests
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE, -- Soft delete flag
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_properties_updated_at BEFORE UPDATE ON properties 
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE properties IS 'Properties managed by Nistula. Includes soft delete support.';
COMMENT ON COLUMN properties.property_code IS 'Unique human-readable identifier for the property.';
COMMENT ON COLUMN properties.is_deleted IS 'Soft delete flag to preserve historical data.';

-- =============================================================================
-- GUESTS
-- =============================================================================
CREATE TABLE guests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,                       -- Unique constraint aids deduplication
    phone TEXT UNIQUE,                       -- Unique constraint aids deduplication
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_guests_updated_at BEFORE UPDATE ON guests 
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE guests IS 'Central guest profile. Deduplicated across channels based on email/phone.';
COMMENT ON COLUMN guests.email IS 'Used for deduplication. A guest contacting via Airbnb and Direct can be merged if emails match.';
COMMENT ON COLUMN guests.phone IS 'Used for deduplication primarily for WhatsApp and Direct contacts.';

-- =============================================================================
-- GUEST_CHANNELS (Identities)
-- =============================================================================
CREATE TABLE guest_channels (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id UUID NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
    channel source_channel NOT NULL,
    channel_user_id TEXT NOT NULL,           -- e.g. WhatsApp phone number, Airbnb user ID
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (channel, channel_user_id)
);

CREATE INDEX idx_guest_channels_guest_id ON guest_channels(guest_id);

COMMENT ON TABLE guest_channels IS 'Links a guest to their identity on each messaging platform.';
COMMENT ON COLUMN guest_channels.channel_user_id IS 'The unique ID provided by the external platform (e.g. phone number).';

-- =============================================================================
-- RESERVATIONS
-- =============================================================================
CREATE TABLE reservations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_ref TEXT NOT NULL UNIQUE,        -- e.g. NIS-2024-0891
    guest_id UUID NOT NULL REFERENCES guests(id),
    property_id UUID NOT NULL REFERENCES properties(id),
    check_in DATE NOT NULL,
    check_out DATE NOT NULL,
    status reservation_status NOT NULL DEFAULT 'enquiry',
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT check_dates CHECK (check_out > check_in)
);

CREATE INDEX idx_reservations_guest_id ON reservations(guest_id);
CREATE INDEX idx_reservations_property_id ON reservations(property_id);

CREATE TRIGGER trg_reservations_updated_at BEFORE UPDATE ON reservations 
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_reservations_audit AFTER INSERT OR UPDATE OR DELETE ON reservations 
    FOR EACH ROW EXECUTE FUNCTION audit_trigger_func();

COMMENT ON TABLE reservations IS 'Booking records. Linked to a guest and a property.';
COMMENT ON COLUMN reservations.booking_ref IS 'Unique reference code used in communications.';

-- =============================================================================
-- CONVERSATIONS
-- =============================================================================
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id UUID NOT NULL REFERENCES guests(id),
    reservation_id UUID REFERENCES reservations(id),  -- Nullable for pre-booking enquiries
    property_id UUID NOT NULL REFERENCES properties(id),
    channel source_channel NOT NULL,
    is_open BOOLEAN NOT NULL DEFAULT TRUE,            -- False when resolved/closed
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_conversations_guest_id ON conversations(guest_id);
CREATE INDEX idx_conversations_reservation_id ON conversations(reservation_id);

CREATE TRIGGER trg_conversations_updated_at BEFORE UPDATE ON conversations 
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE conversations IS 'Logical grouping of messages forming a thread between guest and property.';
COMMENT ON COLUMN conversations.is_open IS 'Tracks if the conversation requires further agent action.';

-- =============================================================================
-- MESSAGES (High Volume)
-- =============================================================================
/* 
   PARTITIONING SUGGESTION: 
   For high volume, partition the `messages` table by `created_at` (e.g., monthly).
   This keeps index sizes manageable and speeds up time-series queries.
   Example:
   CREATE TABLE messages ( ... ) PARTITION BY RANGE (created_at);
   CREATE TABLE messages_2026_05 PARTITION OF messages FOR VALUES FROM ('2026-05-01') TO ('2026-06-01');
*/
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id),
    sender_type message_direction NOT NULL,           -- 'inbound' (from guest) or 'outbound' (from AI/Agent)
    message_text TEXT NOT NULL,
    
    -- Search Optimization: TSVECTOR for fast full-text search across all messages
    search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', message_text)) STORED,
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX idx_messages_search ON messages USING GIN(search_vector);
CREATE INDEX idx_messages_created_at ON messages(created_at DESC);

COMMENT ON TABLE messages IS 'Stores all inbound and outbound messages verbatim. Uses TSVECTOR for optimized full-text search.';
COMMENT ON COLUMN messages.sender_type IS 'Indicates if the message was received from the guest or sent by us.';
COMMENT ON COLUMN messages.search_vector IS 'Automatically generated tsvector for fast keyword searches.';

-- =============================================================================
-- AI_INTERACTIONS
-- =============================================================================
CREATE TABLE ai_interactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    
    -- Classification Details
    query_type query_type NOT NULL,
    sentiment sentiment NOT NULL DEFAULT 'neutral',
    detected_intents TEXT[] NOT NULL DEFAULT '{}',
    
    -- Draft Generation Details
    drafted_reply TEXT NOT NULL,
    model_used TEXT NOT NULL,
    confidence_score NUMERIC(4,3) NOT NULL CHECK (confidence_score BETWEEN 0 AND 1),
    action_routed action_taken NOT NULL,
    tokens_used INTEGER,                              -- Track API cost
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_interactions_message_id ON ai_interactions(message_id);
CREATE INDEX idx_ai_interactions_action ON ai_interactions(action_routed);

COMMENT ON TABLE ai_interactions IS 'Tracks AI drafts, classification confidence, and routing decisions for analytics.';
COMMENT ON COLUMN ai_interactions.drafted_reply IS 'The original reply generated by Claude before any agent edits.';
COMMENT ON COLUMN ai_interactions.confidence_score IS 'Score from 0.0 to 1.0 dictating the action_routed.';

-- =============================================================================
-- AGENT_ACTIONS
-- =============================================================================
CREATE TABLE agent_actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id UUID NOT NULL REFERENCES messages(id),
    agent_id UUID NOT NULL,                           -- Usually references a users/agents table
    action_type agent_action_type NOT NULL,
    edited_text TEXT,                                 -- Present if agent_action_type = 'edited'
    notes TEXT,                                       -- Internal agent reasoning
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_agent_actions_message_id ON agent_actions(message_id);

COMMENT ON TABLE agent_actions IS 'Tracks human agent interactions, approvals, and manual edits overriding the AI.';
COMMENT ON COLUMN agent_actions.edited_text IS 'The final text the agent decided to send if they overrode the AI draft.';

-- =============================================================================
-- AUDIT TRAIL
-- =============================================================================
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    table_name TEXT NOT NULL,
    record_id UUID NOT NULL,
    action TEXT NOT NULL,                             -- 'INSERT', 'UPDATE', 'DELETE'
    old_data JSONB,
    new_data JSONB,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_logs_record ON audit_logs(table_name, record_id);

COMMENT ON TABLE audit_logs IS 'System-wide audit trail for critical entity changes, capturing previous and new JSON states.';

-- =============================================================================
-- ROW LEVEL SECURITY (RLS) IDEAS
-- =============================================================================
/*
  RLS POLICY IDEA (Future Multi-Property / Multi-Tenant Support):
  Agents should only be able to view and reply to messages for properties they manage.
  
  ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
  
  CREATE POLICY agent_property_access ON conversations
      FOR ALL
      USING (
          property_id IN (
              SELECT property_id 
              FROM agent_property_assignments 
              WHERE agent_id = current_setting('app.current_agent_id')::UUID
          )
      );

  This acts as a robust security layer preventing cross-tenant data leakage at the DB level.
*/

-- =============================================================================
-- SAMPLE INSERT STATEMENTS (For Testing)
-- =============================================================================

-- 1. Insert Property
INSERT INTO properties (id, property_code, name, location, base_rate_inr, max_guests)
VALUES ('11111111-1111-1111-1111-111111111111', 'villa-b1', 'Villa B1', 'Assagao, Goa', 18000.00, 6);

-- 2. Insert Guest
INSERT INTO guests (id, full_name, email, phone)
VALUES ('22222222-2222-2222-2222-222222222222', 'Rahul Sharma', 'rahul@example.com', '+919876543210');

-- 3. Insert Channel Identity
INSERT INTO guest_channels (guest_id, channel, channel_user_id)
VALUES ('22222222-2222-2222-2222-222222222222', 'whatsapp', '+919876543210');

-- 4. Insert Reservation
INSERT INTO reservations (id, booking_ref, guest_id, property_id, check_in, check_out, status)
VALUES ('33333333-3333-3333-3333-333333333333', 'NIS-2024-0891', '22222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', '2026-04-20', '2026-04-24', 'enquiry');

-- 5. Insert Conversation
INSERT INTO conversations (id, guest_id, reservation_id, property_id, channel)
VALUES ('44444444-4444-4444-4444-444444444444', '22222222-2222-2222-2222-222222222222', '33333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', 'whatsapp');

-- 6. Insert Inbound Message
INSERT INTO messages (id, conversation_id, sender_type, message_text)
VALUES ('55555555-5555-5555-5555-555555555555', '44444444-4444-4444-4444-444444444444', 'inbound', 'Is the villa available from April 20 to 24?');

-- 7. Insert AI Interaction Metadata
INSERT INTO ai_interactions (message_id, query_type, sentiment, drafted_reply, model_used, confidence_score, action_routed)
VALUES ('55555555-5555-5555-5555-555555555555', 'pre_sales_availability', 'neutral', 'Yes, Villa B1 is available!', 'claude-sonnet-4-20250514', 0.880, 'auto_send');

-- 8. Insert Agent Action (Simulating an agent review/escalation)
INSERT INTO agent_actions (message_id, agent_id, action_type, notes)
VALUES ('55555555-5555-5555-5555-555555555555', gen_random_uuid(), 'approved', 'Looks good to send.');

-- =============================================================================
-- HARDEST DESIGN DECISION
-- =============================================================================
/*
  Hardest Design Decision: Deduplicating Guest Identities vs. Channel Specificity.
  When a guest messages via WhatsApp, we only have their phone number. If they later book 
  via Airbnb, we get an anonymised Airbnb proxy email and user ID. Merging these into a 
  single `guests` profile is inherently challenging because the same human is generating 
  isolated data silos. 
  
  To solve this without corrupting data, I decoupled the core `guests` table from the 
  connection method by introducing the `guest_channels` table. This acts as an identity map. 
  It ensures the `messages` and `conversations` tables can aggressively lock onto a unified 
  `guest_id` regardless of where the message came from. In the application layer, if an 
  email or phone number is later discovered to belong to an existing guest, the system 
  simply adds a new row to `guest_channels` rather than restructuring the historical messages.
*/
