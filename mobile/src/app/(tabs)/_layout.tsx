import { Ionicons } from '@expo/vector-icons';
import { Tabs } from 'expo-router';
import type { ComponentProps } from 'react';
import type { ColorValue } from 'react-native';

import { StudentDataProvider } from '@/lib/student-data';
import { colors, font } from '@/theme';

type IconName = ComponentProps<typeof Ionicons>['name'];

function icon(name: IconName) {
  function TabIcon({ color, size }: { color: ColorValue; size: number }) {
    return (
      <Ionicons name={name} color={typeof color === 'string' ? color : undefined} size={size} />
    );
  }
  return TabIcon;
}

export default function TabLayout() {
  return (
    <StudentDataProvider>
      <Tabs
        screenOptions={{
          headerShown: false,
          tabBarActiveTintColor: colors.accent,
          tabBarInactiveTintColor: colors.muted,
          // As in the clickable demo: white bar, soft top line, 11 pt bold labels.
          tabBarStyle: { backgroundColor: colors.surface, borderTopColor: colors.chip },
          tabBarLabelStyle: { fontSize: font.tiny, fontWeight: '700' },
        }}
      >
        <Tabs.Screen name="index" options={{ title: 'Today', tabBarIcon: icon('sunny-outline') }} />
        <Tabs.Screen
          name="discover"
          options={{ title: 'Discover', tabBarIcon: icon('sparkles-outline') }}
        />
        <Tabs.Screen
          name="groups"
          options={{ title: 'Groups', tabBarIcon: icon('people-outline') }}
        />
        <Tabs.Screen
          name="chats"
          options={{ title: 'Chats', tabBarIcon: icon('chatbubbles-outline') }}
        />
        <Tabs.Screen
          name="profile"
          options={{ title: 'Profile', tabBarIcon: icon('person-circle-outline') }}
        />
      </Tabs>
    </StudentDataProvider>
  );
}
