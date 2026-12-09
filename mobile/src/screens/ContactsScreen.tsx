import React, { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  FlatList,
  Modal,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { api } from '../api/client';
import { colors, radius, spacing } from '../theme/theme';
import { Contact, FollowUp, Interaction, WarmthLevel } from '../types';

const WARMTH_COLORS: Record<WarmthLevel, string> = {
  hot: colors.hot,
  warm: colors.warm,
  cold: colors.cold,
};

export function ContactsScreen() {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [query, setQuery] = useState('');
  const [warmthFilter, setWarmthFilter] = useState<string>('');
  const [refreshing, setRefreshing] = useState(false);

  const [selectedDetail, setSelectedDetail] = useState<{
    contact: Contact;
    interactions: Interaction[];
    followups: FollowUp[];
  } | null>(null);

  const [addVisible, setAddVisible] = useState(false);
  const [newName, setNewName] = useState('');
  const [newCompany, setNewCompany] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newWarmth, setNewWarmth] = useState<WarmthLevel>('warm');

  const loadContacts = useCallback(async () => {
    try {
      const res = await api.listContacts(query, warmthFilter);
      setContacts(res.items);
    } catch {
      // ignore
    }
  }, [query, warmthFilter]);

  useEffect(() => {
    loadContacts();
  }, [loadContacts]);

  const onRefresh = async () => {
    setRefreshing(true);
    await loadContacts();
    setRefreshing(false);
  };

  const openDetail = async (id: number) => {
    try {
      const detail = await api.getContactDetail(id);
      setSelectedDetail(detail);
    } catch (err: unknown) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Failed to load contact');
    }
  };

  const handleCreate = async () => {
    if (!newName.trim()) {
      Alert.alert('Name Required', 'Enter a contact name.');
      return;
    }
    try {
      await api.createContact({
        name: newName.trim(),
        company: newCompany.trim(),
        email: newEmail.trim(),
        warmth: newWarmth,
      });
      setNewName('');
      setNewCompany('');
      setNewEmail('');
      setAddVisible(false);
      await loadContacts();
    } catch (err: unknown) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Could not create contact');
    }
  };

  const handleDelete = (id: number) => {
    Alert.alert('Delete Contact', 'Remove this contact and their timeline?', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: async () => {
          await api.deleteContact(id);
          setSelectedDetail(null);
          await loadContacts();
        },
      },
    ]);
  };

  return (
    <View style={styles.container}>
      <View style={styles.searchRow}>
        <View style={styles.searchBox}>
          <Ionicons name="search" size={18} color={colors.textMuted} />
          <TextInput
            style={styles.searchInput}
            placeholder="Search name, company, notes..."
            placeholderTextColor={colors.textMuted}
            value={query}
            onChangeText={setQuery}
          />
        </View>
        <TouchableOpacity style={styles.addBtn} onPress={() => setAddVisible(true)}>
          <Ionicons name="add" size={24} color={colors.text} />
        </TouchableOpacity>
      </View>

      <View style={styles.filterRow}>
        {(['', 'hot', 'warm', 'cold'] as const).map((w) => (
          <TouchableOpacity
            key={w || 'all'}
            style={[styles.filterChip, warmthFilter === w && styles.filterChipActive]}
            onPress={() => setWarmthFilter(w)}
          >
            <Text style={[styles.filterText, warmthFilter === w && styles.filterTextActive]}>
              {w ? w.toUpperCase() : 'ALL'}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <FlatList
        data={contacts}
        keyExtractor={(item) => String(item.id)}
        contentContainerStyle={styles.listContent}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.primary} />}
        ListEmptyComponent={
          <Text style={styles.emptyText}>No contacts yet. Record a voice note on Home or tap + to add one.</Text>
        }
        renderItem={({ item }) => (
          <TouchableOpacity style={styles.card} onPress={() => openDetail(item.id)}>
            <View style={styles.cardTop}>
              <Text style={styles.cardName}>{item.name}</Text>
              <View style={[styles.badge, { borderColor: WARMTH_COLORS[item.warmth] }]}>
                <Text style={[styles.badgeText, { color: WARMTH_COLORS[item.warmth] }]}>
                  {item.warmth.toUpperCase()}
                </Text>
              </View>
            </View>
            {(item.role || item.company) && (
              <Text style={styles.cardSub}>
                {[item.role, item.company].filter(Boolean).join(' · ')}
              </Text>
            )}
            {item.tags.length > 0 && (
              <View style={styles.tagRow}>
                {item.tags.map((t) => (
                  <Text key={t} style={styles.tag}>#{t}</Text>
                ))}
              </View>
            )}
          </TouchableOpacity>
        )}
      />

      {/* Contact Detail Modal */}
      <Modal visible={!!selectedDetail} animationType="slide" transparent>
        <View style={styles.modalBackdrop}>
          <View style={styles.modalSheet}>
            {selectedDetail && (
              <ScrollView>
                <View style={styles.modalHeader}>
                  <Text style={styles.modalTitle}>{selectedDetail.contact.name}</Text>
                  <TouchableOpacity onPress={() => setSelectedDetail(null)}>
                    <Ionicons name="close" size={24} color={colors.textMuted} />
                  </TouchableOpacity>
                </View>
                <Text style={styles.cardSub}>
                  {[selectedDetail.contact.role, selectedDetail.contact.company, selectedDetail.contact.email]
                    .filter(Boolean)
                    .join(' · ') || 'No details yet'}
                </Text>

                <Text style={styles.sectionHeader}>Recent Interactions</Text>
                {selectedDetail.interactions.length === 0 ? (
                  <Text style={styles.emptySmall}>No logged interactions yet.</Text>
                ) : (
                  selectedDetail.interactions.map((inter) => (
                    <View key={inter.id} style={styles.timelineItem}>
                      <Text style={styles.timelineDate}>{new Date(inter.occurred_at).toLocaleDateString()}</Text>
                      <Text style={styles.timelineBody}>{inter.summary}</Text>
                    </View>
                  ))
                )}

                <TouchableOpacity
                  style={styles.deleteBtn}
                  onPress={() => handleDelete(selectedDetail.contact.id)}
                >
                  <Text style={styles.deleteBtnText}>Delete Contact</Text>
                </TouchableOpacity>
              </ScrollView>
            )}
          </View>
        </View>
      </Modal>

      {/* Add Contact Modal */}
      <Modal visible={addVisible} animationType="slide" transparent>
        <View style={styles.modalBackdrop}>
          <View style={styles.modalSheet}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>New Contact</Text>
              <TouchableOpacity onPress={() => setAddVisible(false)}>
                <Ionicons name="close" size={24} color={colors.textMuted} />
              </TouchableOpacity>
            </View>
            <TextInput
              style={styles.input}
              placeholder="Full name *"
              placeholderTextColor={colors.textMuted}
              value={newName}
              onChangeText={setNewName}
            />
            <TextInput
              style={styles.input}
              placeholder="Company"
              placeholderTextColor={colors.textMuted}
              value={newCompany}
              onChangeText={setNewCompany}
            />
            <TextInput
              style={styles.input}
              placeholder="Email"
              placeholderTextColor={colors.textMuted}
              value={newEmail}
              onChangeText={setNewEmail}
              keyboardType="email-address"
              autoCapitalize="none"
            />
            <View style={styles.filterRow}>
              {(['hot', 'warm', 'cold'] as WarmthLevel[]).map((w) => (
                <TouchableOpacity
                  key={w}
                  style={[styles.filterChip, newWarmth === w && styles.filterChipActive]}
                  onPress={() => setNewWarmth(w)}
                >
                  <Text style={[styles.filterText, newWarmth === w && styles.filterTextActive]}>
                    {w.toUpperCase()}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
            <TouchableOpacity style={styles.saveBtn} onPress={handleCreate}>
              <Text style={styles.saveBtnText}>Save Contact</Text>
            </TouchableOpacity>
          </View>
        </View>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg, padding: spacing.md },
  searchRow: { flexDirection: 'row', gap: spacing.sm, marginBottom: spacing.sm },
  searchBox: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: spacing.md,
  },
  searchInput: { flex: 1, color: colors.text, paddingVertical: 12, fontSize: 14 },
  addBtn: {
    width: 48,
    borderRadius: radius.md,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  filterRow: { flexDirection: 'row', gap: 8, marginBottom: spacing.md },
  filterChip: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: radius.full,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  filterChipActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  filterText: { color: colors.textMuted, fontSize: 12, fontWeight: '700' },
  filterTextActive: { color: colors.text },
  listContent: { paddingBottom: 40 },
  emptyText: { color: colors.textMuted, textAlign: 'center', marginTop: 48, lineHeight: 20 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.sm,
  },
  cardTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  cardName: { color: colors.text, fontSize: 17, fontWeight: '700' },
  badge: { borderWidth: 1, borderRadius: radius.full, paddingHorizontal: 8, paddingVertical: 2 },
  badgeText: { fontSize: 10, fontWeight: '800' },
  cardSub: { color: colors.textMuted, fontSize: 13, marginTop: 4 },
  tagRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 },
  tag: { color: colors.accent, fontSize: 12, fontWeight: '600' },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.7)',
    justifyContent: 'flex-end',
  },
  modalSheet: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    padding: spacing.lg,
    maxHeight: '82%',
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.sm,
  },
  modalTitle: { color: colors.text, fontSize: 22, fontWeight: '800' },
  sectionHeader: {
    color: colors.text,
    fontSize: 14,
    fontWeight: '700',
    marginTop: spacing.md,
    marginBottom: spacing.xs,
  },
  emptySmall: { color: colors.textMuted, fontSize: 13 },
  timelineItem: {
    backgroundColor: colors.bg,
    borderRadius: radius.sm,
    padding: spacing.sm,
    marginBottom: spacing.xs,
  },
  timelineDate: { color: colors.accent, fontSize: 11, fontWeight: '700' },
  timelineBody: { color: colors.text, fontSize: 13, marginTop: 2, lineHeight: 18 },
  input: {
    backgroundColor: colors.bg,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    color: colors.text,
    paddingHorizontal: spacing.md,
    paddingVertical: 12,
    marginBottom: spacing.sm,
  },
  saveBtn: {
    backgroundColor: colors.primary,
    borderRadius: radius.md,
    paddingVertical: 14,
    alignItems: 'center',
  },
  saveBtnText: { color: colors.text, fontWeight: '700', fontSize: 15 },
  deleteBtn: {
    marginTop: spacing.lg,
    borderWidth: 1,
    borderColor: colors.danger,
    borderRadius: radius.md,
    paddingVertical: 12,
    alignItems: 'center',
  },
  deleteBtnText: { color: colors.danger, fontWeight: '700' },
});
