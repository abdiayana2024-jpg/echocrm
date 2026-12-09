import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Linking,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { Audio } from 'expo-av';
import * as Haptics from 'expo-haptics';
import { Ionicons } from '@expo/vector-icons';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { colors, radius, spacing } from '../theme/theme';
import { DashboardSummary, VoiceProcessResult } from '../types';

const SAMPLE_PROMPTS = [
  'Met Sarah Chen at the SaaS conference, she is CTO at Horizon Labs. Remind me to send the proposal deck next Tuesday.',
  'Coffee with Marcus Reid from Studio Nova. He is interested in a redesign quote, follow up tomorrow by email.',
  'Spoke with Priya Patel on WhatsApp, she runs an AI agency. Remind me to share our case study in 3 days.',
];

export function HomeScreen() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const [recording, setRecording] = useState<Audio.Recording | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [processing, setProcessing] = useState(false);
  const [lastResult, setLastResult] = useState<VoiceProcessResult | null>(null);

  const loadDashboard = useCallback(async () => {
    try {
      const data = await api.getDashboard();
      setSummary(data);
    } catch {
      // ignore initial offline error
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const onRefresh = async () => {
    setRefreshing(true);
    await loadDashboard();
    setRefreshing(false);
  };

  const toggleRecording = async () => {
    if (isRecording && recording) {
      setIsRecording(false);
      await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      try {
        await recording.stopAndUnloadAsync();
        const uri = recording.getURI();
        setRecording(null);

        if (uri) {
          setProcessing(true);
          try {
            const res = await api.uploadVoiceAudio(uri, transcript);
            setLastResult(res);
            setTranscript('');
            await loadDashboard();
          } catch (err: unknown) {
            const msg = err instanceof Error ? err.message : 'Upload failed';
            Alert.alert(
              'Audio Recorded',
              `${msg}\n\nTip: Type or dictate your note in the box below and tap "Turn Into Action" to use the built-in offline NLP engine.`
            );
          } finally {
            setProcessing(false);
          }
        }
      } catch {
        setRecording(null);
      }
      return;
    }

    try {
      const perm = await Audio.requestPermissionsAsync();
      if (!perm.granted) {
        Alert.alert('Microphone Permission', 'Please allow microphone access to record voice notes.');
        return;
      }
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: true,
      });
      await Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
      const { recording: rec } = await Audio.Recording.createAsync(
        Audio.RecordingOptionsPresets.HIGH_QUALITY
      );
      setRecording(rec);
      setIsRecording(true);
    } catch {
      Alert.alert('Recording Unavailable', 'Microphone recording is not supported on this device/simulator. You can type or dictate below.');
    }
  };

  const handleProcessText = async () => {
    if (transcript.trim().length < 3) {
      Alert.alert('Empty Note', 'Speak or type a quick note about who you met and what to do next.');
      return;
    }
    setProcessing(true);
    try {
      await Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      const res = await api.processVoiceTranscript(transcript.trim());
      setLastResult(res);
      setTranscript('');
      await loadDashboard();
    } catch (err: unknown) {
      Alert.alert('Processing Failed', err instanceof Error ? err.message : 'Could not reach server');
    } finally {
      setProcessing(false);
    }
  };

  const openDraftEmail = (res: VoiceProcessResult) => {
    const email = res.contact.email || '';
    const subject = encodeURIComponent(res.followup.draft_subject);
    const body = encodeURIComponent(res.followup.draft_message);
    Linking.openURL(`mailto:${email}?subject=${subject}&body=${body}`);
  };

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.primary} />}
    >
      <Text style={styles.greeting}>
        Hi {user?.full_name?.split(' ')[0] || 'there'}
      </Text>
      <Text style={styles.subGreeting}>Log a 15-second voice note — EchoCRM handles the rest.</Text>

      {/* Stats Row */}
      <View style={styles.statsRow}>
        <View style={styles.statCard}>
          <Text style={styles.statValue}>{summary?.stats.total_contacts ?? 0}</Text>
          <Text style={styles.statLabel}>Contacts</Text>
        </View>
        <View style={styles.statCard}>
          <Text style={[styles.statValue, { color: colors.hot }]}>
            {summary?.stats.hot_contacts ?? 0}
          </Text>
          <Text style={styles.statLabel}>Hot Leads</Text>
        </View>
        <View style={styles.statCard}>
          <Text style={[styles.statValue, { color: colors.accent }]}>
            {summary?.stats.pending_followups ?? 0}
          </Text>
          <Text style={styles.statLabel}>Follow-ups</Text>
        </View>
      </View>

      {/* Voice Capture Hub */}
      <View style={styles.voiceCard}>
        <TouchableOpacity
          style={[styles.micButton, isRecording && styles.micButtonRecording]}
          onPress={toggleRecording}
          activeOpacity={0.85}
        >
          <Ionicons name={isRecording ? 'stop' : 'mic'} size={36} color={colors.text} />
        </TouchableOpacity>
        <Text style={styles.micHint}>
          {isRecording
            ? 'Recording... Tap to stop & extract actions'
            : 'Tap to Record Voice Note (or type/dictate below)'}
        </Text>

        <TextInput
          style={styles.transcriptInput}
          placeholder='e.g. "Met Alex at the meetup, runs a Shopify brand. Remind me to send portfolio next Tuesday."'
          placeholderTextColor={colors.textMuted}
          value={transcript}
          onChangeText={setTranscript}
          multiline
          numberOfLines={3}
        />

        <TouchableOpacity
          style={[styles.actionBtn, processing && { opacity: 0.6 }]}
          onPress={handleProcessText}
          disabled={processing}
        >
          {processing ? (
            <ActivityIndicator color={colors.text} />
          ) : (
            <>
              <Ionicons name="sparkles" size={18} color={colors.text} />
              <Text style={styles.actionBtnText}>Turn Into Contact & Follow-Up</Text>
            </>
          )}
        </TouchableOpacity>

        <Text style={styles.sampleLabel}>Try a sample note:</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.sampleRow}>
          {SAMPLE_PROMPTS.map((sample, idx) => (
            <TouchableOpacity
              key={idx}
              style={styles.sampleChip}
              onPress={() => setTranscript(sample)}
            >
              <Text style={styles.sampleChipText} numberOfLines={2}>
                {sample}
              </Text>
            </TouchableOpacity>
          ))}
        </ScrollView>
      </View>

      {/* Instant Result Card */}
      {lastResult && (
        <View style={styles.resultCard}>
          <View style={styles.resultHeader}>
            <Ionicons name="checkmark-circle" size={20} color={colors.success} />
            <Text style={styles.resultTitle}>
              {lastResult.contact_created ? 'Contact Created' : 'Contact Updated'} & Follow-Up Scheduled
            </Text>
          </View>

          <Text style={styles.resultName}>
            {lastResult.contact.name}
            {lastResult.contact.company ? ` · ${lastResult.contact.company}` : ''}
          </Text>
          {lastResult.contact.tags.length > 0 && (
            <View style={styles.tagRow}>
              {lastResult.contact.tags.map((t) => (
                <View key={t} style={styles.tag}>
                  <Text style={styles.tagText}>#{t}</Text>
                </View>
              ))}
            </View>
          )}

          <View style={styles.followupBox}>
            <Text style={styles.followupLabel}>NEXT ACTION ({lastResult.followup.channel.toUpperCase()})</Text>
            <Text style={styles.followupTitle}>{lastResult.followup.title}</Text>
            <Text style={styles.followupDue}>
              Due: {new Date(lastResult.followup.due_at).toLocaleString()}
            </Text>
          </View>

          <TouchableOpacity style={styles.draftBtn} onPress={() => openDraftEmail(lastResult)}>
            <Ionicons name="mail-outline" size={18} color={colors.text} />
            <Text style={styles.draftBtnText}>Open Pre-Drafted Follow-Up</Text>
          </TouchableOpacity>
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.md, paddingBottom: 40 },
  greeting: { fontSize: 26, fontWeight: '800', color: colors.text },
  subGreeting: { fontSize: 14, color: colors.textMuted, marginTop: 4, marginBottom: spacing.md },
  statsRow: { flexDirection: 'row', gap: spacing.sm, marginBottom: spacing.md },
  statCard: {
    flex: 1,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
  },
  statValue: { fontSize: 24, fontWeight: '800', color: colors.text },
  statLabel: { fontSize: 12, color: colors.textMuted, marginTop: 2 },
  voiceCard: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
  },
  micButton: {
    width: 84,
    height: 84,
    borderRadius: radius.full,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: colors.primary,
    shadowOpacity: 0.45,
    shadowRadius: 16,
    elevation: 8,
  },
  micButtonRecording: {
    backgroundColor: colors.danger,
  },
  micHint: {
    color: colors.textMuted,
    fontSize: 13,
    marginTop: spacing.sm,
    marginBottom: spacing.md,
    textAlign: 'center',
  },
  transcriptInput: {
    width: '100%',
    minHeight: 84,
    backgroundColor: colors.bg,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    color: colors.text,
    padding: spacing.md,
    textAlignVertical: 'top',
    fontSize: 14,
  },
  actionBtn: {
    width: '100%',
    flexDirection: 'row',
    gap: 8,
    backgroundColor: colors.primary,
    borderRadius: radius.md,
    paddingVertical: 14,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: spacing.sm,
  },
  actionBtnText: { color: colors.text, fontWeight: '700', fontSize: 15 },
  sampleLabel: {
    alignSelf: 'flex-start',
    color: colors.textMuted,
    fontSize: 12,
    marginTop: spacing.md,
    marginBottom: spacing.xs,
  },
  sampleRow: { width: '100%' },
  sampleChip: {
    width: 240,
    backgroundColor: colors.bg,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.sm,
    padding: spacing.sm,
    marginRight: spacing.sm,
  },
  sampleChipText: { color: colors.textMuted, fontSize: 12, lineHeight: 16 },
  resultCard: {
    marginTop: spacing.md,
    backgroundColor: colors.surfaceElevated,
    borderRadius: radius.lg,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.success,
  },
  resultHeader: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: spacing.xs },
  resultTitle: { color: colors.success, fontWeight: '700', fontSize: 13 },
  resultName: { color: colors.text, fontSize: 19, fontWeight: '800' },
  tagRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: spacing.xs },
  tag: {
    backgroundColor: colors.bg,
    borderRadius: radius.full,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  tagText: { color: colors.accent, fontSize: 12, fontWeight: '600' },
  followupBox: {
    backgroundColor: colors.bg,
    borderRadius: radius.md,
    padding: spacing.sm,
    marginTop: spacing.sm,
  },
  followupLabel: { color: colors.textMuted, fontSize: 11, fontWeight: '700' },
  followupTitle: { color: colors.text, fontSize: 15, fontWeight: '700', marginTop: 2 },
  followupDue: { color: colors.warning, fontSize: 12, marginTop: 4 },
  draftBtn: {
    flexDirection: 'row',
    gap: 8,
    backgroundColor: colors.success,
    borderRadius: radius.md,
    paddingVertical: 12,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: spacing.sm,
  },
  draftBtnText: { color: colors.text, fontWeight: '700', fontSize: 14 },
});
