import React, { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  FlatList,
  Linking,
  RefreshControl,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { api } from '../api/client';
import { colors, radius, spacing } from '../theme/theme';
import { FollowUp } from '../types';

export function FollowUpsScreen() {
  const [items, setItems] = useState<FollowUp[]>([]);
  const [filter, setFilter] = useState<'pending' | 'completed'>('pending');
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await api.listFollowUps(filter);
      setItems(res.items);
    } catch {
      // ignore
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  const onRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  const handleComplete = async (id: number) => {
    await api.completeFollowUp(id);
    await load();
  };

  const handleSnooze = async (id: number) => {
    await api.snoozeFollowUp(id, 2);
    await load();
  };

  const handleSendDraft = (item: FollowUp) => {
    const body = encodeURIComponent(item.draft_message || item.title);
    const subject = encodeURIComponent(item.draft_subject || item.title);

    if (item.channel === 'whatsapp' && item.contact_phone) {
      const cleanPhone = item.contact_phone.replace(/[^\d]/g, '');
      Linking.openURL(`https://wa.me/${cleanPhone}?text=${body}`);
      return;
    }
    if (item.channel === 'sms' && item.contact_phone) {
      Linking.openURL(`sms:${item.contact_phone}?body=${body}`);
      return;
    }
    if (item.channel === 'call' && item.contact_phone) {
      Linking.openURL(`tel:${item.contact_phone}`);
      return;
    }
    Linking.openURL(`mailto:${item.contact_email || ''}?subject=${subject}&body=${body}`).catch(
      () => Alert.alert('Draft Message', item.draft_message || item.title)
    );
  };

  return (
    <View style={styles.container}>
      <View style={styles.tabs}>
        <TouchableOpacity
          style={[styles.tab, filter === 'pending' && styles.tabActive]}
          onPress={() => setFilter('pending')}
        >
          <Text style={[styles.tabText, filter === 'pending' && styles.tabTextActive]}>Pending</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.tab, filter === 'completed' && styles.tabActive]}
          onPress={() => setFilter('completed')}
        >
          <Text style={[styles.tabText, filter === 'completed' && styles.tabTextActive]}>
            Completed
          </Text>
        </TouchableOpacity>
      </View>

      <FlatList
        data={items}
        keyExtractor={(item) => String(item.id)}
        contentContainerStyle={{ paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.primary} />}
        ListEmptyComponent={
          <Text style={styles.empty}>
            {filter === 'pending'
              ? 'All caught up! Record a voice note to schedule your next follow-up.'
              : 'No completed follow-ups yet.'}
          </Text>
        }
        renderItem={({ item }) => (
          <View style={styles.card}>
            <View style={styles.cardHeader}>
              <Text style={styles.contactName}>{item.contact_name || 'General'}</Text>
              <Text style={styles.channelPill}>{item.channel.toUpperCase()}</Text>
            </View>
            <Text style={styles.title}>{item.title}</Text>
            <Text style={styles.due}>
              Due {new Date(item.due_at).toLocaleString()} · Priority: {item.priority}
            </Text>

            {!!item.draft_message && (
              <View style={styles.draftBox}>
                <Text style={styles.draftText} numberOfLines={3}>
                  {item.draft_message}
                </Text>
              </View>
            )}

            {filter === 'pending' && (
              <View style={styles.actions}>
                <TouchableOpacity style={styles.btnSend} onPress={() => handleSendDraft(item)}>
                  <Ionicons name="send" size={14} color={colors.text} />
                  <Text style={styles.btnText}>Send Draft</Text>
                </TouchableOpacity>
                <TouchableOpacity style={styles.btnSnooze} onPress={() => handleSnooze(item.id)}>
                  <Text style={styles.btnMutedText}>+2d</Text>
                </TouchableOpacity>
                <TouchableOpacity style={styles.btnDone} onPress={() => handleComplete(item.id)}>
                  <Ionicons name="checkmark" size={16} color={colors.text} />
                </TouchableOpacity>
              </View>
            )}
          </View>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg, padding: spacing.md },
  tabs: {
    flexDirection: 'row',
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: 4,
    marginBottom: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  tab: { flex: 1, paddingVertical: 10, alignItems: 'center', borderRadius: radius.sm },
  tabActive: { backgroundColor: colors.primary },
  tabText: { color: colors.textMuted, fontWeight: '700', fontSize: 14 },
  tabTextActive: { color: colors.text },
  empty: { color: colors.textMuted, textAlign: 'center', marginTop: 48, lineHeight: 20 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.sm,
  },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  contactName: { color: colors.accent, fontWeight: '700', fontSize: 13 },
  channelPill: { color: colors.textMuted, fontSize: 11, fontWeight: '700' },
  title: { color: colors.text, fontSize: 16, fontWeight: '700', marginTop: 4 },
  due: { color: colors.warning, fontSize: 12, marginTop: 4 },
  draftBox: {
    backgroundColor: colors.bg,
    borderRadius: radius.sm,
    padding: spacing.sm,
    marginTop: spacing.sm,
  },
  draftText: { color: colors.textMuted, fontSize: 12, lineHeight: 17 },
  actions: { flexDirection: 'row', gap: 8, marginTop: spacing.sm },
  btnSend: {
    flex: 1,
    flexDirection: 'row',
    gap: 6,
    backgroundColor: colors.primary,
    borderRadius: radius.sm,
    paddingVertical: 10,
    alignItems: 'center',
    justifyContent: 'center',
  },
  btnSnooze: {
    backgroundColor: colors.surfaceElevated,
    borderRadius: radius.sm,
    paddingHorizontal: 14,
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.border,
  },
  btnDone: {
    backgroundColor: colors.success,
    borderRadius: radius.sm,
    paddingHorizontal: 14,
    justifyContent: 'center',
  },
  btnText: { color: colors.text, fontWeight: '700', fontSize: 13 },
  btnMutedText: { color: colors.textMuted, fontWeight: '700', fontSize: 13 },
});
