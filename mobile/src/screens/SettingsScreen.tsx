import React, { useEffect, useState } from 'react';
import {
  Alert,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { api, getApiBaseUrl, setApiBaseUrl } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { colors, radius, spacing } from '../theme/theme';

export function SettingsScreen() {
  const { user, signOut } = useAuth();
  const [url, setUrl] = useState('');
  const [statusText, setStatusText] = useState('');

  useEffect(() => {
    getApiBaseUrl().then(setUrl);
  }, []);

  const handleSaveUrl = async () => {
    await setApiBaseUrl(url);
    try {
      const h = await api.health();
      setStatusText(`Connected (${h.ai_provider})`);
    } catch {
      setStatusText('Saved, but could not reach /health');
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.card}>
        <Text style={styles.label}>SIGNED IN AS</Text>
        <Text style={styles.value}>{user?.full_name}</Text>
        <Text style={styles.sub}>{user?.email}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>BACKEND API URL</Text>
        <TextInput
          style={styles.input}
          value={url}
          onChangeText={setUrl}
          autoCapitalize="none"
          placeholder="https://your-echocrm-api.onrender.com"
          placeholderTextColor={colors.textMuted}
        />
        <TouchableOpacity style={styles.btn} onPress={handleSaveUrl}>
          <Text style={styles.btnText}>Save & Test Connection</Text>
        </TouchableOpacity>
        {!!statusText && <Text style={styles.status}>{statusText}</Text>}
      </View>

      <TouchableOpacity
        style={styles.logoutBtn}
        onPress={() =>
          Alert.alert('Sign Out', 'Sign out of EchoCRM?', [
            { text: 'Cancel', style: 'cancel' },
            { text: 'Sign Out', style: 'destructive', onPress: signOut },
          ])
        }
      >
        <Text style={styles.logoutText}>Sign Out</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg, padding: spacing.md },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.md,
  },
  label: { color: colors.textMuted, fontSize: 11, fontWeight: '700', marginBottom: 6 },
  value: { color: colors.text, fontSize: 18, fontWeight: '700' },
  sub: { color: colors.textMuted, fontSize: 13, marginTop: 2 },
  input: {
    backgroundColor: colors.bg,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.sm,
    color: colors.text,
    padding: 12,
    marginBottom: spacing.sm,
  },
  btn: {
    backgroundColor: colors.primary,
    borderRadius: radius.sm,
    paddingVertical: 12,
    alignItems: 'center',
  },
  btnText: { color: colors.text, fontWeight: '700' },
  status: { color: colors.accent, fontSize: 12, marginTop: 8 },
  logoutBtn: {
    borderWidth: 1,
    borderColor: colors.danger,
    borderRadius: radius.md,
    paddingVertical: 14,
    alignItems: 'center',
    marginTop: spacing.md,
  },
  logoutText: { color: colors.danger, fontWeight: '700', fontSize: 15 },
});
