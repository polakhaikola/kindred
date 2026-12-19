import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { startCrashReporting } from '@/lib/crash-reporting';
import { SessionProvider, useSession } from '@/lib/session';
import { colors } from '@/theme';

// Before the first render, so a crash while starting is reported too.
startCrashReporting();

function RootStack() {
  const { status, me } = useSession();

  // Reading the tokens from secure storage takes a moment on a slow phone.
  if (status === 'starting') {
    return (
      <View style={styles.starting} accessibilityLabel="Loading Kindred">
        <ActivityIndicator color={colors.accent} size="large" />
      </View>
    );
  }

  const signedIn = status === 'signedIn';
  // Until the 18+ confirmation and core consent are given, only the consent screen opens
  // (day 13). Offline at start, /me is unknown and the tabs open; the API still refuses
  // profile calls without consent.
  const needsConsent = signedIn && me?.consent_required === true;
  // Stack.Protected hides screens whose guard is false, so a signed-out student can only
  // reach the login screen, and a signed-in one never sees it.
  return (
    <Stack
      screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }}
    >
      <Stack.Protected guard={signedIn && !needsConsent}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="dating" options={{ presentation: 'modal' }} />
        <Stack.Screen name="delete-account" options={{ presentation: 'modal' }} />
      </Stack.Protected>
      <Stack.Protected guard={needsConsent}>
        <Stack.Screen name="consent" />
      </Stack.Protected>
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="login" />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <SessionProvider>
        <StatusBar style="dark" />
        <RootStack />
      </SessionProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  starting: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.background,
  },
});
