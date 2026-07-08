import 'dart:convert';
import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Shop',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        brightness: Brightness.dark,
        scaffoldBackgroundColor: const Color(0xFF0B0F19),
        colorScheme: const ColorScheme.dark(
          primary: Color(0xFF8B5CF6), // Neon Purple
          secondary: Color(0xFFEC4899), // Neon Pink
          surface: Color(0xFF1E293B),
          background: Color(0xFF0B0F19),
          error: Color(0xFFEF4444),
        ),
        textTheme: TextTheme(
          headlineMedium: const TextStyle(fontWeight: FontWeight.bold, color: Colors.white, letterSpacing: 0.5),
          titleLarge: const TextStyle(fontWeight: FontWeight.bold, color: Colors.white),
          bodyMedium: TextStyle(color: Colors.white.withOpacity(0.9)),
          bodySmall: TextStyle(color: Colors.white.withOpacity(0.7)),
        ),
      ),
      home: const SessionGate(),
    );
  }
}

// ---------------------------------------------------------------------------
// Config / State Management
// ---------------------------------------------------------------------------
class AppState {
  static String apiBaseUrl = "http://localhost:8000/api/v1";
  static String? token;
  static String? username;
  static int? userId;
  static String sessionId = DateTime.now().millisecondsSinceEpoch.toString();

  // A/B test variant tracked from backend
  static String? abVariant;
  static int? abExperimentId;
}

// ---------------------------------------------------------------------------
// Error Parser
// ---------------------------------------------------------------------------
String _parseDetail(dynamic detail) {
  if (detail == null) return "An unexpected error occurred.";
  if (detail is String) return detail;
  if (detail is List) {
    try {
      final messages = detail.map((e) {
        if (e is Map) {
          final loc = e["loc"] is List ? (e["loc"] as List).last.toString() : "field";
          final msg = e["msg"] ?? "invalid value";
          final field = loc[0].toUpperCase() + loc.substring(1);
          return "$field: $msg";
        }
        return e.toString();
      }).join("\n");
      return messages.isNotEmpty ? messages : "Validation error";
    } catch (_) {
      return detail.toString();
    }
  }
  return detail.toString();
}

// ---------------------------------------------------------------------------
// Reusable Glassmorphism Card
// ---------------------------------------------------------------------------
class GlassCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final EdgeInsetsGeometry? margin;
  final double borderRadius;
  final double blur;
  final Color? color;
  final Border? border;

  const GlassCard({
    super.key,
    required this.child,
    this.padding,
    this.margin,
    this.borderRadius = 20,
    this.blur = 15,
    this.color,
    this.border,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: margin,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(borderRadius),
        child: BackdropFilter(
          filter: ImageFilter.blur(sigmaX: blur, sigmaY: blur),
          child: Container(
            padding: padding,
            decoration: BoxDecoration(
              color: color ?? Colors.white.withOpacity(0.04),
              borderRadius: BorderRadius.circular(borderRadius),
              border: border ?? Border.all(
                color: Colors.white.withOpacity(0.08),
                width: 1.0,
              ),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withOpacity(0.2),
                  blurRadius: 16,
                  spreadRadius: -4,
                )
              ],
            ),
            child: child,
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Premium Gradient Background Wrapper
// ---------------------------------------------------------------------------
class GradientBackground extends StatelessWidget {
  final Widget child;
  const GradientBackground({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        // Dark background base
        Container(color: const Color(0xFF090D16)),
        // Glowing Orb 1 (Top Left)
        Positioned(
          top: -100,
          left: -100,
          child: Container(
            width: 350,
            height: 350,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              boxShadow: [
                BoxShadow(
                  color: const Color(0xFF8B5CF6).withOpacity(0.12),
                  blurRadius: 100,
                  spreadRadius: 50,
                ),
              ],
            ),
          ),
        ),
        // Glowing Orb 2 (Bottom Right)
        Positioned(
          bottom: -150,
          right: -100,
          child: Container(
            width: 400,
            height: 400,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              boxShadow: [
                BoxShadow(
                  color: const Color(0xFFEC4899).withOpacity(0.08),
                  blurRadius: 120,
                  spreadRadius: 60,
                ),
              ],
            ),
          ),
        ),
        Scaffold(
          backgroundColor: Colors.transparent,
          body: child,
        ),
      ],
    );
  }
}

// ---------------------------------------------------------------------------
// Gatekeeper for Session Check
// ---------------------------------------------------------------------------
class SessionGate extends StatefulWidget {
  const SessionGate({super.key});

  @override
  State<SessionGate> createState() => _SessionGateState();
}

class _SessionGateState extends State<SessionGate> {
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _checkSession();
  }

  Future<void> _checkSession() async {
    final prefs = await SharedPreferences.getInstance();
    final savedToken = prefs.getString('jwt_token');
    final savedUrl = prefs.getString('api_url');
    final savedUser = prefs.getString('username');
    final savedUserId = prefs.getInt('user_id');

    if (savedUrl != null) {
      AppState.apiBaseUrl = savedUrl;
    }
    if (savedToken != null && savedUser != null && savedUserId != null) {
      AppState.token = savedToken;
      AppState.username = savedUser;
      AppState.userId = savedUserId;
    }

    setState(() {
      _isLoading = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Scaffold(
        body: Center(
          child: CircularProgressIndicator(),
        ),
      );
    }
    return AppState.token != null ? const MainNavigationScreen() : const LoginScreen();
  }
}

// ---------------------------------------------------------------------------
// Login Screen
// ---------------------------------------------------------------------------
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _usernameController = TextEditingController(text: "aditya");
  final _passwordController = TextEditingController(text: "password123");
  final _apiUrlController = TextEditingController(text: AppState.apiBaseUrl);
  bool _isObscure = true;
  bool _isLoading = false;
  String? _errorMessage;

  Future<void> _handleLogin() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    final apiUrl = _apiUrlController.text.trim();
    final username = _usernameController.text.trim();
    final password = _passwordController.text;

    try {
      final response = await http.post(
        Uri.parse("$apiUrl/auth/login"),
        headers: {"Content-Type": "application/json"},
        body: jsonEncode({"username": username, "password": password}),
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        final token = data["access_token"];

        // Get Profile details to get user ID
        final profileResp = await http.get(
          Uri.parse("$apiUrl/auth/me"),
          headers: {"Authorization": "Bearer $token"},
        );

        if (profileResp.statusCode == 200) {
          final profileData = jsonDecode(profileResp.body);
          final userId = profileData["id"];

          final prefs = await SharedPreferences.getInstance();
          await prefs.setString('jwt_token', token);
          await prefs.setString('api_url', apiUrl);
          await prefs.setString('username', username);
          await prefs.setInt('user_id', userId);

          AppState.token = token;
          AppState.apiBaseUrl = apiUrl;
          AppState.username = username;
          AppState.userId = userId;

          if (mounted) {
            Navigator.pushReplacement(
              context,
              MaterialPageRoute(builder: (_) => const MainNavigationScreen()),
            );
          }
        } else {
          setState(() {
            _errorMessage = "Failed to load user profile";
          });
        }
      } else {
        final data = jsonDecode(response.body);
        setState(() {
          _errorMessage = _parseDetail(data["detail"]);
        });
      }
    } catch (e) {
      setState(() {
        _errorMessage = "Connection failed. Verify API Host/Port. (e: $e)";
      });
    } finally {
      setState(() {
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return GradientBackground(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Logo
              Center(
                child: Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.03),
                    shape: BoxShape.circle,
                    border: Border.all(color: Colors.white.withOpacity(0.08)),
                  ),
                  child: const Icon(
                    Icons.shopping_bag_rounded,
                    size: 64,
                    color: Color(0xFF8B5CF6),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              const Text(
                "SHOP",
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 36,
                  fontWeight: FontWeight.w900,
                  letterSpacing: 2,
                  color: Colors.white,
                ),
              ),
              const Text(
                "Personalized Product Recommendation Engine",
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 12, color: Colors.white60),
              ),
              const SizedBox(height: 36),

              // Glass Card for inputs
              GlassCard(
                padding: const EdgeInsets.all(24),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Text(
                      "Welcome Back",
                      style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold, color: Colors.white),
                    ),
                    const SizedBox(height: 4),
                    const Text(
                      "Login to check your A/B test variant recommendations",
                      style: TextStyle(fontSize: 12, color: Colors.white60),
                    ),
                    const SizedBox(height: 24),
                    if (_errorMessage != null)
                      Container(
                        padding: const EdgeInsets.all(12),
                        margin: const EdgeInsets.only(bottom: 16),
                        decoration: BoxDecoration(
                          color: Colors.redAccent.withOpacity(0.1),
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: Colors.redAccent.withOpacity(0.3)),
                        ),
                        child: Text(
                          _errorMessage!,
                          style: const TextStyle(color: Colors.redAccent, fontSize: 13, fontWeight: FontWeight.w500),
                        ),
                      ),
                    TextField(
                      controller: _apiUrlController,
                      decoration: InputDecoration(
                        labelText: "API URL Host",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.dns, color: Colors.white38),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _usernameController,
                      decoration: InputDecoration(
                        labelText: "Username",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.person, color: Colors.white38),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _passwordController,
                      obscureText: _isObscure,
                      decoration: InputDecoration(
                        labelText: "Password",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.lock, color: Colors.white38),
                        suffixIcon: IconButton(
                          icon: Icon(
                            _isObscure ? Icons.visibility_off : Icons.visibility,
                            color: Colors.white38,
                          ),
                          onPressed: () => setState(() => _isObscure = !_isObscure),
                        ),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 24),
                    Container(
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(
                          colors: [Color(0xFF8B5CF6), Color(0xFFEC4899)],
                          begin: Alignment.centerLeft,
                          end: Alignment.centerRight,
                        ),
                        borderRadius: BorderRadius.circular(12),
                        boxShadow: [
                          BoxShadow(
                            color: const Color(0xFF8B5CF6).withOpacity(0.3),
                            blurRadius: 12,
                            spreadRadius: -2,
                          )
                        ],
                      ),
                      child: ElevatedButton(
                        onPressed: _isLoading ? null : _handleLogin,
                        style: ElevatedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 16),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(12),
                          ),
                          backgroundColor: Colors.transparent,
                          foregroundColor: Colors.white,
                          elevation: 0,
                          shadowColor: Colors.transparent,
                        ),
                        child: _isLoading
                            ? const SizedBox(
                                height: 20,
                                width: 20,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Text(
                                "LOGIN",
                                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15, letterSpacing: 1),
                              ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              TextButton(
                onPressed: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(builder: (_) => const RegisterScreen()),
                  );
                },
                child: const Text(
                  "Don't have an account? Register Here",
                  style: TextStyle(color: Color(0xFFEC4899), fontSize: 13, fontWeight: FontWeight.w600),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Register Screen
// ---------------------------------------------------------------------------
class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _emailController = TextEditingController();
  final _usernameController = TextEditingController();
  final _passwordController = TextEditingController();
  final _firstNameController = TextEditingController();
  final _lastNameController = TextEditingController();
  bool _isLoading = false;
  String? _errorMessage;

  Future<void> _handleRegister() async {
    final email = _emailController.text.trim();
    final username = _usernameController.text.trim();
    final password = _passwordController.text;

    if (email.isEmpty) {
      setState(() => _errorMessage = "Email cannot be empty");
      return;
    }
    if (username.length < 3) {
      setState(() => _errorMessage = "Username must be at least 3 characters");
      return;
    }
    if (password.length < 8) {
      setState(() => _errorMessage = "Password must be at least 8 characters");
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final response = await http.post(
        Uri.parse("${AppState.apiBaseUrl}/auth/register"),
        headers: {"Content-Type": "application/json"},
        body: jsonEncode({
          "email": email,
          "username": username,
          "password": password,
          "first_name": _firstNameController.text.trim(),
          "last_name": _lastNameController.text.trim(),
        }),
      );

      if (response.statusCode == 201) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text("Registration successful! Please login.")),
          );
          Navigator.pop(context);
        }
      } else {
        final data = jsonDecode(response.body);
        setState(() {
          _errorMessage = _parseDetail(data["detail"]);
        });
      }
    } catch (e) {
      setState(() {
        _errorMessage = "Connection error. Verify Host. (e: $e)";
      });
    } finally {
      setState(() {
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return GradientBackground(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 48.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text(
                "Create Account",
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 28, fontWeight: FontWeight.w900, color: Colors.white, letterSpacing: 0.5),
              ),
              const SizedBox(height: 4),
              const Text(
                "Get assigned to an A/B test cohort & unlock personalized recommendations",
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 12, color: Colors.white54),
              ),
              const SizedBox(height: 28),
              GlassCard(
                padding: const EdgeInsets.all(24),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (_errorMessage != null)
                      Container(
                        padding: const EdgeInsets.all(12),
                        margin: const EdgeInsets.only(bottom: 16),
                        decoration: BoxDecoration(
                          color: Colors.redAccent.withOpacity(0.1),
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: Colors.redAccent.withOpacity(0.3)),
                        ),
                        child: Text(
                          _errorMessage!,
                          style: const TextStyle(color: Colors.redAccent, fontSize: 13, fontWeight: FontWeight.w500),
                        ),
                      ),
                    TextField(
                      controller: _firstNameController,
                      decoration: InputDecoration(
                        labelText: "First Name",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.person_outline, color: Colors.white38),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _lastNameController,
                      decoration: InputDecoration(
                        labelText: "Last Name",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.person_outline, color: Colors.white38),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _emailController,
                      keyboardType: TextInputType.emailAddress,
                      decoration: InputDecoration(
                        labelText: "Email",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.email_outlined, color: Colors.white38),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _usernameController,
                      decoration: InputDecoration(
                        labelText: "Username",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.person, color: Colors.white38),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _passwordController,
                      obscureText: true,
                      decoration: InputDecoration(
                        labelText: "Password (Min 8 chars)",
                        labelStyle: const TextStyle(color: Colors.white38),
                        prefixIcon: const Icon(Icons.lock_outline, color: Colors.white38),
                        filled: true,
                        fillColor: Colors.white.withOpacity(0.02),
                        enabledBorder: OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                    const SizedBox(height: 24),
                    Container(
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(
                          colors: [Color(0xFF8B5CF6), Color(0xFFEC4899)],
                          begin: Alignment.centerLeft,
                          end: Alignment.centerRight,
                        ),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: ElevatedButton(
                        onPressed: _isLoading ? null : _handleRegister,
                        style: ElevatedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 16),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          backgroundColor: Colors.transparent,
                          foregroundColor: Colors.white,
                          elevation: 0,
                          shadowColor: Colors.transparent,
                        ),
                        child: _isLoading
                            ? const SizedBox(
                                height: 20,
                                width: 20,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Text(
                                "REGISTER",
                                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15, letterSpacing: 1),
                              ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text(
                  "Back to Login",
                  style: TextStyle(color: Colors.white60, fontSize: 13),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Main Navigation / Tabs Scaffold
// ---------------------------------------------------------------------------
class MainNavigationScreen extends StatefulWidget {
  const MainNavigationScreen({super.key});

  @override
  State<MainNavigationScreen> createState() => _MainNavigationScreenState();
}

class _MainNavigationScreenState extends State<MainNavigationScreen> {
  int _currentIndex = 0;
  int _cartCount = 0;

  final List<Widget> _screens = [
    const HomeScreen(),
    const SearchScreen(),
    const CartScreen(),
    const ProfileScreen(),
  ];

  @override
  void initState() {
    super.initState();
    _fetchCartCount();
  }

  Future<void> _fetchCartCount() async {
    try {
      final response = await http.get(
        Uri.parse("${AppState.apiBaseUrl}/products/cart"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        final List data = jsonDecode(response.body);
        setState(() {
          _cartCount = data.fold<int>(0, (sum, item) => sum + (item["quantity"] as int));
        });
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    return GradientBackground(
      child: Scaffold(
        backgroundColor: Colors.transparent,
        body: _screens[_currentIndex],
        bottomNavigationBar: ClipRect(
          child: BackdropFilter(
            filter: ImageFilter.blur(sigmaX: 20, sigmaY: 20),
            child: Container(
              decoration: BoxDecoration(
                color: Colors.white.withOpacity(0.02),
                border: Border(
                  top: BorderSide(color: Colors.white.withOpacity(0.06), width: 1.0),
                ),
              ),
              child: NavigationBar(
                selectedIndex: _currentIndex,
                onDestinationSelected: (index) {
                  setState(() {
                    _currentIndex = index;
                  });
                  _fetchCartCount();
                },
                backgroundColor: Colors.transparent,
                indicatorColor: const Color(0xFF8B5CF6).withOpacity(0.2),
                destinations: [
                  const NavigationDestination(
                    icon: Icon(Icons.home_outlined, color: Colors.white60),
                    selectedIcon: Icon(Icons.home, color: Color(0xFF8B5CF6)),
                    label: 'Home',
                  ),
                  const NavigationDestination(
                    icon: Icon(Icons.search_outlined, color: Colors.white60),
                    selectedIcon: Icon(Icons.search, color: Color(0xFF8B5CF6)),
                    label: 'Search',
                  ),
                  NavigationDestination(
                    icon: Badge(
                      label: Text(_cartCount.toString(), style: const TextStyle(color: Colors.white)),
                      isLabelVisible: _cartCount > 0,
                      backgroundColor: const Color(0xFFEC4899),
                      child: const Icon(Icons.shopping_cart_outlined, color: Colors.white60),
                    ),
                    selectedIcon: Badge(
                      label: Text(_cartCount.toString(), style: const TextStyle(color: Colors.white)),
                      isLabelVisible: _cartCount > 0,
                      backgroundColor: const Color(0xFFEC4899),
                      child: const Icon(Icons.shopping_cart, color: Color(0xFF8B5CF6)),
                    ),
                    label: 'Cart',
                  ),
                  const NavigationDestination(
                    icon: Icon(Icons.developer_mode_outlined, color: Colors.white60),
                    selectedIcon: Icon(Icons.developer_mode, color: Color(0xFF8B5CF6)),
                    label: 'Console',
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Home Screen (Personalized recommendations + catalog list)
// ---------------------------------------------------------------------------
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  List<dynamic> _recommendations = [];
  List<dynamic> _categories = [];
  List<dynamic> _products = [];
  String _modelName = "Loading...";
  String? _abVariant;
  bool _isRecsLoading = true;
  bool _isCatalogLoading = true;

  @override
  void initState() {
    super.initState();
    _loadAll();
  }

  Future<void> _loadAll() async {
    await _fetchCategories();
    await _fetchRecommendations();
    await _fetchCatalog();
  }

  Future<void> _fetchCategories() async {
    try {
      final response = await http.get(Uri.parse("${AppState.apiBaseUrl}/products/categories"));
      if (response.statusCode == 200) {
        setState(() {
          _categories = jsonDecode(response.body);
        });
      }
    } catch (_) {}
  }

  Future<void> _fetchRecommendations() async {
    setState(() {
      _isRecsLoading = true;
    });
    try {
      final response = await http.get(
        Uri.parse("${AppState.apiBaseUrl}/recommendations/"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        setState(() {
          _recommendations = data["recommendations"] ?? [];
          _modelName = data["model_used"]?.toString().toUpperCase() ?? "UNKNOWN";
          _abVariant = data["ab_variant"];
          AppState.abVariant = data["ab_variant"];
          AppState.abExperimentId = data["ab_experiment_id"];
          _isRecsLoading = false;
        });
      }
    } catch (_) {
      setState(() => _isRecsLoading = false);
    }
  }

  Future<void> _fetchCatalog() async {
    setState(() {
      _isCatalogLoading = true;
    });
    try {
      final response = await http.get(
        Uri.parse("${AppState.apiBaseUrl}/products/"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        setState(() {
          _products = data["products"] ?? [];
          _isCatalogLoading = false;
        });
      }
    } catch (_) {
      setState(() => _isCatalogLoading = false);
    }
  }

  Future<void> _trackEvent(int productId, String eventType) async {
    try {
      await http.post(
        Uri.parse("${AppState.apiBaseUrl}/events/track"),
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer ${AppState.token}"
        },
        body: jsonEncode({
          "product_id": productId,
          "event_type": eventType,
          "session_id": AppState.sessionId,
          "device": "desktop",
          "metadata_json": jsonEncode({
            "ab_variant": AppState.abVariant,
            "experiment_id": AppState.abExperimentId,
          })
        }),
      );
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(6),
              decoration: BoxDecoration(
                color: const Color(0xFF8B5CF6).withOpacity(0.15),
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Icon(Icons.flash_on, color: Color(0xFF8B5CF6), size: 20),
            ),
            const SizedBox(width: 10),
            const Text(
              "SHOP",
              style: TextStyle(fontWeight: FontWeight.w900, letterSpacing: 1.5, fontSize: 22),
            ),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh, color: Colors.white70),
            onPressed: _loadAll,
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _loadAll,
        color: const Color(0xFF8B5CF6),
        backgroundColor: const Color(0xFF1E293B),
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // User info header
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 20.0, vertical: 12.0),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      "Hi, ${AppState.username ?? 'Shopper'}",
                      style: const TextStyle(fontSize: 20, color: Colors.white, fontWeight: FontWeight.bold),
                    ),
                    if (_abVariant != null)
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [Color(0xFFEC4899), Color(0xFF8B5CF6)],
                          ),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          "Variant $_abVariant Group",
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w800,
                            color: Colors.white,
                          ),
                        ),
                      ),
                  ],
                ),
              ),

              // Categories Horizontal List
              if (_categories.isNotEmpty) ...[
                const Padding(
                  padding: EdgeInsets.symmetric(horizontal: 20.0, vertical: 8.0),
                  child: Text("Explore Categories", style: TextStyle(fontSize: 14, color: Colors.white54, fontWeight: FontWeight.w600)),
                ),
                SizedBox(
                  height: 48,
                  child: ListView.builder(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.only(left: 20.0),
                    itemCount: _categories.length,
                    itemBuilder: (context, index) {
                      final cat = _categories[index];
                      return Container(
                        margin: const EdgeInsets.only(right: 8.0),
                        child: FilterChip(
                          label: Text(cat["name"], style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w500)),
                          onSelected: (_) {
                            Navigator.push(
                              context,
                              MaterialPageRoute(
                                builder: (_) => SearchScreen(initialQuery: cat["name"]),
                              ),
                            );
                          },
                          backgroundColor: Colors.white.withOpacity(0.03),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(20),
                            side: BorderSide(color: Colors.white.withOpacity(0.06)),
                          ),
                        ),
                      );
                    },
                  ),
                ),
              ],

              // Recommendations Section
              Padding(
                padding: const EdgeInsets.only(left: 20.0, right: 20.0, top: 24.0, bottom: 12.0),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      "Recommended For You",
                      style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, letterSpacing: 0.2),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                      decoration: BoxDecoration(
                        color: const Color(0xFF8B5CF6).withOpacity(0.12),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: const Color(0xFF8B5CF6).withOpacity(0.2)),
                      ),
                      child: Text(
                        "AI: $_modelName",
                        style: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w900,
                          color: Color(0xFFA78BFA),
                        ),
                      ),
                    ),
                  ],
                ),
              ),

              _isRecsLoading
                  ? const SizedBox(
                      height: 180,
                      child: Center(child: CircularProgressIndicator(color: Color(0xFF8B5CF6))),
                    )
                  : _recommendations.isEmpty
                      ? Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 20.0, vertical: 12.0),
                          child: GlassCard(
                            padding: const EdgeInsets.all(20),
                            child: const Row(
                              children: [
                                Icon(Icons.info_outline, color: Colors.white54),
                                SizedBox(width: 12),
                                Expanded(
                                  child: Text(
                                    "No recommendations generated yet. Interact more to train ML models!",
                                    style: TextStyle(color: Colors.white70, fontSize: 13),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        )
                      : SizedBox(
                          height: 250,
                          child: ListView.builder(
                            scrollDirection: Axis.horizontal,
                            padding: const EdgeInsets.only(left: 20.0),
                            itemCount: _recommendations.length,
                            itemBuilder: (context, index) {
                              final rec = _recommendations[index];
                              return GestureDetector(
                                onTap: () {
                                  _trackEvent(rec["product_id"], "click");
                                  Navigator.push(
                                    context,
                                    MaterialPageRoute(
                                      builder: (_) => ProductDetailScreen(productId: rec["product_id"]),
                                    ),
                                  );
                                },
                                child: Container(
                                  width: 170,
                                  margin: const EdgeInsets.only(right: 12.0, bottom: 6),
                                  child: GlassCard(
                                    padding: EdgeInsets.zero,
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Expanded(
                                          child: Container(
                                            decoration: BoxDecoration(
                                              gradient: LinearGradient(
                                                colors: [
                                                  const Color(0xFF8B5CF6).withOpacity(0.1),
                                                  const Color(0xFFEC4899).withOpacity(0.04),
                                                ],
                                                begin: Alignment.topLeft,
                                                end: Alignment.bottomRight,
                                              ),
                                              borderRadius: const BorderRadius.only(
                                                topLeft: Radius.circular(20),
                                                topRight: Radius.circular(20),
                                              ),
                                            ),
                                            width: double.infinity,
                                            child: const Icon(Icons.shopping_bag_outlined, size: 50, color: Color(0xFF8B5CF6)),
                                          ),
                                        ),
                                        Padding(
                                          padding: const EdgeInsets.all(12.0),
                                          child: Column(
                                            crossAxisAlignment: CrossAxisAlignment.start,
                                            children: [
                                              Text(
                                                rec["name"] ?? "Product",
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                                              ),
                                              Text(
                                                rec["brand"] ?? "Brand",
                                                style: const TextStyle(fontSize: 11, color: Colors.white54),
                                              ),
                                              const SizedBox(height: 8),
                                              Row(
                                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                                children: [
                                                  Text(
                                                    "\$${rec['price']}",
                                                    style: const TextStyle(
                                                      fontWeight: FontWeight.w900,
                                                      fontSize: 14,
                                                      color: Color(0xFFEC4899),
                                                    ),
                                                  ),
                                                  Row(
                                                    children: [
                                                      const Icon(Icons.star_rounded, size: 14, color: Colors.amber),
                                                      Text(
                                                        " ${((rec['avg_rating'] ?? 0.0) as num).toDouble().toStringAsFixed(1)}",
                                                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.bold),
                                                      ),
                                                    ],
                                                  ),
                                                ],
                                              ),
                                            ],
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                              );
                            },
                          ),
                        ),

              // General Catalog List
              const Padding(
                padding: EdgeInsets.only(left: 20.0, right: 20.0, top: 28.0, bottom: 16.0),
                child: Text(
                  "All Products",
                  style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, letterSpacing: 0.2),
                ),
              ),

              _isCatalogLoading
                  ? const Center(child: CircularProgressIndicator(color: Color(0xFF8B5CF6)))
                  : GridView.builder(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      padding: const EdgeInsets.symmetric(horizontal: 20.0),
                      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                        crossAxisCount: 2,
                        childAspectRatio: 0.72,
                        crossAxisSpacing: 12,
                        mainAxisSpacing: 12,
                      ),
                      itemCount: _products.length,
                      itemBuilder: (context, index) {
                        final p = _products[index];
                        return GestureDetector(
                          onTap: () {
                            _trackEvent(p["id"], "click");
                            Navigator.push(
                              context,
                              MaterialPageRoute(
                                builder: (_) => ProductDetailScreen(productId: p["id"]),
                              ),
                            );
                          },
                          child: GlassCard(
                            padding: EdgeInsets.zero,
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Expanded(
                                  child: Container(
                                    width: double.infinity,
                                    decoration: BoxDecoration(
                                      color: Colors.white.withOpacity(0.01),
                                      borderRadius: const BorderRadius.only(
                                        topLeft: Radius.circular(20),
                                        topRight: Radius.circular(20),
                                      ),
                                    ),
                                    child: const Icon(Icons.image_search_outlined, size: 48, color: Colors.white30),
                                  ),
                                ),
                                Padding(
                                  padding: const EdgeInsets.all(12.0),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        p["name"] ?? "Item",
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                                      ),
                                      Text(
                                        p["brand"] ?? "Brand",
                                        style: const TextStyle(fontSize: 11, color: Colors.white54),
                                      ),
                                      const SizedBox(height: 8),
                                      Row(
                                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                        children: [
                                          Text(
                                            "\$${p['price']}",
                                            style: const TextStyle(
                                              fontWeight: FontWeight.w900,
                                              fontSize: 14,
                                              color: Color(0xFF8B5CF6),
                                            ),
                                          ),
                                          Row(
                                            children: [
                                              const Icon(Icons.star_rounded, size: 14, color: Colors.amber),
                                              Text(
                                                " ${((p['avg_rating'] ?? 0.0) as num).toDouble().toStringAsFixed(1)}",
                                                style: const TextStyle(fontSize: 11, fontWeight: FontWeight.bold),
                                              ),
                                            ],
                                          ),
                                        ],
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
              const SizedBox(height: 32),
            ],
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Product Detail Screen
// ---------------------------------------------------------------------------
class ProductDetailScreen extends StatefulWidget {
  final int productId;
  const ProductDetailScreen({super.key, required this.productId});

  @override
  State<ProductDetailScreen> createState() => _ProductDetailScreenState();
}

class _ProductDetailScreenState extends State<ProductDetailScreen> {
  Map<String, dynamic>? _product;
  bool _isLoading = true;
  bool _isAdding = false;
  int _userRatingSelection = 5;

  @override
  void initState() {
    super.initState();
    _loadProductDetails();
  }

  Future<void> _loadProductDetails() async {
    setState(() => _isLoading = true);
    try {
      final response = await http.get(
        Uri.parse("${AppState.apiBaseUrl}/products/${widget.productId}"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        setState(() {
          _product = jsonDecode(response.body);
          _isLoading = false;
        });
        _trackEvent("view");
      }
    } catch (_) {
      setState(() => _isLoading = false);
    }
  }

  Future<void> _trackEvent(String eventType) async {
    try {
      await http.post(
        Uri.parse("${AppState.apiBaseUrl}/events/track"),
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer ${AppState.token}"
        },
        body: jsonEncode({
          "product_id": widget.productId,
          "event_type": eventType,
          "session_id": AppState.sessionId,
          "device": "desktop",
          "metadata_json": jsonEncode({
            "ab_variant": AppState.abVariant,
            "experiment_id": AppState.abExperimentId,
          })
        }),
      );
    } catch (_) {}
  }

  Future<void> _addToCart() async {
    setState(() => _isAdding = true);
    try {
      final response = await http.post(
        Uri.parse("${AppState.apiBaseUrl}/products/cart"),
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer ${AppState.token}"
        },
        body: jsonEncode({"product_id": widget.productId, "quantity": 1}),
      );

      if (response.statusCode == 201) {
        _trackEvent("add_to_cart");
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text("Added to Cart successfully!")),
          );
        }
      }
    } catch (_) {}
    setState(() => _isAdding = false);
  }

  Future<void> _submitRating() async {
    try {
      final response = await http.post(
        Uri.parse("${AppState.apiBaseUrl}/products/ratings"),
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer ${AppState.token}"
        },
        body: jsonEncode({
          "product_id": widget.productId,
          "score": _userRatingSelection,
        }),
      );

      if (response.statusCode == 200) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text("Rating submitted successfully!")),
          );
        }
        _loadProductDetails();
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const GradientBackground(
        child: Center(child: CircularProgressIndicator(color: Color(0xFF8B5CF6))),
      );
    }

    if (_product == null) {
      return const GradientBackground(
        child: Center(child: Text("Product details not found")),
      );
    }

    final p = _product!;

    return GradientBackground(
      child: Scaffold(
        backgroundColor: Colors.transparent,
        appBar: AppBar(
          backgroundColor: Colors.transparent,
          elevation: 0,
          title: Text(p["name"] ?? "Product Detail"),
        ),
        body: SingleChildScrollView(
          padding: const EdgeInsets.only(bottom: 24.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Product Image frame
              Container(
                height: 250,
                width: double.infinity,
                margin: const EdgeInsets.all(20),
                child: GlassCard(
                  padding: EdgeInsets.zero,
                  child: Center(
                    child: Icon(Icons.shopping_bag_outlined, size: 96, color: const Color(0xFF8B5CF6).withOpacity(0.8)),
                  ),
                ),
              ),

              // Glass container for details
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 20.0),
                child: GlassCard(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Text(
                              p["name"] ?? "",
                              style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
                            ),
                          ),
                          Text(
                            "\$${p['price']}",
                            style: const TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.w900,
                              color: Color(0xFFEC4899),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Row(
                        children: [
                          Text(
                            p["brand"] ?? "BrandName",
                            style: const TextStyle(fontSize: 14, color: Colors.white54, fontWeight: FontWeight.w600),
                          ),
                          const Spacer(),
                          const Icon(Icons.star_rounded, color: Colors.amber, size: 18),
                          Text(
                            " ${((p['avg_rating'] ?? 0.0) as num).toDouble().toStringAsFixed(1)} ",
                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                          ),
                          Text(
                            "(${p['rating_count']} reviews)",
                            style: const TextStyle(color: Colors.white38, fontSize: 12),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      const Divider(color: Colors.white12),
                      const SizedBox(height: 16),
                      const Text(
                        "Description",
                        style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.white),
                      ),
                      const SizedBox(height: 8),
                      Text(
                        p["description"] ?? "No description provided.",
                        style: const TextStyle(fontSize: 14, color: Colors.white70, height: 1.4),
                      ),
                      const SizedBox(height: 24),
                      const Divider(color: Colors.white12),
                      const SizedBox(height: 16),

                      // Rate Product form
                      const Text(
                        "Submit Your Rating",
                        style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                      ),
                      const SizedBox(height: 8),
                      Row(
                        children: [
                          for (int i = 1; i <= 5; i++)
                            IconButton(
                              icon: Icon(
                                _userRatingSelection >= i ? Icons.star_rounded : Icons.star_border_rounded,
                                color: Colors.amber,
                                size: 32,
                              ),
                              onPressed: () {
                                setState(() {
                                  _userRatingSelection = i;
                                });
                              },
                            ),
                          const Spacer(),
                          ElevatedButton(
                            onPressed: _submitRating,
                            style: ElevatedButton.styleFrom(
                              backgroundColor: Colors.amber,
                              foregroundColor: Colors.black,
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                            ),
                            child: const Text("Submit", style: TextStyle(fontWeight: FontWeight.bold)),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
        bottomNavigationBar: SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(20.0),
            child: Container(
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [Color(0xFF8B5CF6), Color(0xFFEC4899)],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                ),
                borderRadius: BorderRadius.circular(16),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFF8B5CF6).withOpacity(0.3),
                    blurRadius: 16,
                    spreadRadius: -2,
                  )
                ],
              ),
              child: ElevatedButton(
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 16),
                  backgroundColor: Colors.transparent,
                  foregroundColor: Colors.white,
                  shadowColor: Colors.transparent,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                ),
                onPressed: _isAdding ? null : _addToCart,
                child: _isAdding
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2),
                      )
                    : const Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.shopping_cart_checkout),
                          SizedBox(width: 8),
                          Text("ADD TO CART", style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15, letterSpacing: 0.5)),
                        ],
                      ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Search Screen
// ---------------------------------------------------------------------------
class SearchScreen extends StatefulWidget {
  final String? initialQuery;
  const SearchScreen({super.key, this.initialQuery});

  @override
  State<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends State<SearchScreen> {
  final _searchController = TextEditingController();
  List<dynamic> _searchResults = [];
  bool _isLoading = false;

  @override
  void initState() {
    super.initState();
    if (widget.initialQuery != null) {
      _searchController.text = widget.initialQuery!;
      _executeSearch(widget.initialQuery!);
    }
  }

  Future<void> _executeSearch(String query) async {
    if (query.isEmpty) return;
    setState(() => _isLoading = true);

    try {
      final response = await http.get(
        Uri.parse("${AppState.apiBaseUrl}/products/search/query?q=${Uri.encodeComponent(query)}"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        setState(() {
          _searchResults = data["products"] ?? [];
          _isLoading = false;
        });
        _trackSearchEvent(query);
      }
    } catch (_) {
      setState(() => _isLoading = false);
    }
  }

  Future<void> _trackSearchEvent(String query) async {
    try {
      await http.post(
        Uri.parse("${AppState.apiBaseUrl}/events/track"),
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer ${AppState.token}"
        },
        body: jsonEncode({
          "event_type": "search",
          "search_query": query,
          "session_id": AppState.sessionId,
          "device": "desktop",
          "metadata_json": jsonEncode({
            "ab_variant": AppState.abVariant,
            "experiment_id": AppState.abExperimentId,
          })
        }),
      );
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        title: const Text("Search Catalog"),
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20.0, vertical: 10.0),
            child: TextField(
              controller: _searchController,
              decoration: InputDecoration(
                hintText: "Search categories, brands, products...",
                hintStyle: const TextStyle(color: Colors.white30),
                prefixIcon: const Icon(Icons.search, color: Colors.white60),
                suffixIcon: IconButton(
                  icon: const Icon(Icons.clear, color: Colors.white60),
                  onPressed: () {
                    _searchController.clear();
                    setState(() => _searchResults = []);
                  },
                ),
                filled: true,
                fillColor: Colors.white.withOpacity(0.03),
                enabledBorder: OutlineInputBorder(
                  borderSide: BorderSide(color: Colors.white.withOpacity(0.08)),
                  borderRadius: BorderRadius.circular(16),
                ),
                focusedBorder: OutlineInputBorder(
                  borderSide: const BorderSide(color: Color(0xFF8B5CF6)),
                  borderRadius: BorderRadius.circular(16),
                ),
              ),
              onSubmitted: _executeSearch,
            ),
          ),
          _isLoading
              ? const Expanded(child: Center(child: CircularProgressIndicator(color: Color(0xFF8B5CF6))))
              : _searchResults.isEmpty
                  ? const Expanded(
                      child: Center(
                        child: Text("Search for active products above.", style: TextStyle(color: Colors.white38)),
                      ),
                    )
                  : Expanded(
                      child: ListView.builder(
                        padding: const EdgeInsets.symmetric(horizontal: 20.0),
                        itemCount: _searchResults.length,
                        itemBuilder: (context, index) {
                          final item = _searchResults[index];
                          return Container(
                            margin: const EdgeInsets.only(bottom: 8.0),
                            child: GlassCard(
                              padding: const EdgeInsets.symmetric(vertical: 4.0),
                              child: ListTile(
                                leading: Container(
                                  height: 40,
                                  width: 40,
                                  decoration: BoxDecoration(
                                    color: const Color(0xFF8B5CF6).withOpacity(0.1),
                                    borderRadius: BorderRadius.circular(8),
                                  ),
                                  child: const Icon(Icons.shopping_bag_outlined, color: Color(0xFF8B5CF6)),
                                ),
                                title: Text(item["name"] ?? "", style: const TextStyle(fontWeight: FontWeight.bold)),
                                subtitle: Text("${item['brand']}  |  \$${item['price']}", style: const TextStyle(color: Colors.white54)),
                                trailing: const Icon(Icons.chevron_right, color: Colors.white30),
                                onTap: () {
                                  Navigator.push(
                                    context,
                                    MaterialPageRoute(
                                      builder: (_) => ProductDetailScreen(productId: item["id"]),
                                    ),
                                  );
                                },
                              ),
                            ),
                          );
                        },
                      ),
                    ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Cart Screen
// ---------------------------------------------------------------------------
class CartScreen extends StatefulWidget {
  const CartScreen({super.key});

  @override
  State<CartScreen> createState() => _CartScreenState();
}

class _CartScreenState extends State<CartScreen> {
  List<dynamic> _cartItems = [];
  bool _isLoading = true;
  double _totalPrice = 0.0;

  @override
  void initState() {
    super.initState();
    _fetchCart();
  }

  Future<void> _fetchCart() async {
    setState(() => _isLoading = true);
    try {
      final response = await http.get(
        Uri.parse("${AppState.apiBaseUrl}/products/cart"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        final List data = jsonDecode(response.body);
        setState(() {
          _cartItems = data;
          _totalPrice = data.fold<double>(
            0.0,
            (sum, item) => sum + ((item["price"] as num) * (item["quantity"] as num)),
          );
          _isLoading = false;
        });
      }
    } catch (_) {
      setState(() => _isLoading = false);
    }
  }

  Future<void> _removeCartItem(int productId) async {
    try {
      final response = await http.delete(
        Uri.parse("${AppState.apiBaseUrl}/products/cart?product_id=$productId"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        _fetchCart();
      }
    } catch (_) {}
  }

  Future<void> _checkout() async {
    if (_cartItems.isEmpty) return;
    try {
      final response = await http.post(
        Uri.parse("${AppState.apiBaseUrl}/products/orders"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 201) {
        for (var item in _cartItems) {
          _trackPurchaseEvent(item["product_id"]);
        }

        if (mounted) {
          showDialog(
            context: context,
            builder: (context) => AlertDialog(
              backgroundColor: const Color(0xFF1E293B),
              surfaceTintColor: Colors.transparent,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
              title: const Text("Order Placed!"),
              content: const Text("Your order was placed successfully. Real-time recommendation training notified."),
              actions: [
                TextButton(
                  onPressed: () {
                    Navigator.pop(context);
                    _fetchCart();
                  },
                  child: const Text("OK", style: TextStyle(color: Color(0xFF8B5CF6), fontWeight: FontWeight.bold)),
                )
              ],
            ),
          );
        }
      }
    } catch (_) {}
  }

  Future<void> _trackPurchaseEvent(int productId) async {
    try {
      await http.post(
        Uri.parse("${AppState.apiBaseUrl}/events/track"),
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer ${AppState.token}"
        },
        body: jsonEncode({
          "product_id": productId,
          "event_type": "purchase",
          "session_id": AppState.sessionId,
          "device": "desktop",
          "metadata_json": jsonEncode({
            "ab_variant": AppState.abVariant,
            "experiment_id": AppState.abExperimentId,
          })
        }),
      );
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Scaffold(
        backgroundColor: Colors.transparent,
        body: Center(child: CircularProgressIndicator(color: Color(0xFF8B5CF6))),
      );
    }

    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        title: const Text("Shopping Cart"),
      ),
      body: _cartItems.isEmpty
          ? const Center(child: Text("Your cart is empty.", style: TextStyle(color: Colors.white38)))
          : Column(
              children: [
                Expanded(
                  child: ListView.builder(
                    padding: const EdgeInsets.symmetric(horizontal: 20.0, vertical: 10.0),
                    itemCount: _cartItems.length,
                    itemBuilder: (context, index) {
                      final item = _cartItems[index];
                      return Container(
                        margin: const EdgeInsets.only(bottom: 12.0),
                        child: GlassCard(
                          padding: const EdgeInsets.symmetric(vertical: 8),
                          child: ListTile(
                            leading: Container(
                              height: 48,
                              width: 48,
                              decoration: BoxDecoration(
                                color: Colors.white.withOpacity(0.02),
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(Icons.shopping_bag_outlined, color: Color(0xFFEC4899)),
                            ),
                            title: Text(item["product_name"] ?? "", style: const TextStyle(fontWeight: FontWeight.bold)),
                            subtitle: Text("Qty: ${item['quantity']}  |  \$${item['price']}", style: const TextStyle(color: Colors.white54)),
                            trailing: IconButton(
                              icon: const Icon(Icons.delete_outline, color: Color(0xFFEF4444)),
                              onPressed: () => _removeCartItem(item["product_id"]),
                            ),
                          ),
                        ),
                      );
                    },
                  ),
                ),

                // Glass container summary details
                GlassCard(
                  borderRadius: 24,
                  margin: const EdgeInsets.all(20.0),
                  padding: const EdgeInsets.all(24.0),
                  child: Column(
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          const Text("Total Balance:", style: TextStyle(fontSize: 16, color: Colors.white60, fontWeight: FontWeight.w500)),
                          Text(
                            "\$${_totalPrice.toStringAsFixed(2)}",
                            style: const TextStyle(
                              fontSize: 24,
                              fontWeight: FontWeight.w900,
                              color: Color(0xFFEC4899),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 20),
                      Container(
                        width: double.infinity,
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [Color(0xFF8B5CF6), Color(0xFFEC4899)],
                            begin: Alignment.centerLeft,
                            end: Alignment.centerRight,
                          ),
                          borderRadius: BorderRadius.circular(16),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFF8B5CF6).withOpacity(0.3),
                              blurRadius: 16,
                              spreadRadius: -2,
                            )
                          ],
                        ),
                        child: ElevatedButton(
                          style: ElevatedButton.styleFrom(
                            padding: const EdgeInsets.symmetric(vertical: 16),
                            backgroundColor: Colors.transparent,
                            foregroundColor: Colors.white,
                            shadowColor: Colors.transparent,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                          ),
                          onPressed: _checkout,
                          child: const Text(
                            "CHECKOUT",
                            style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16, letterSpacing: 0.5),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
    );
  }
}

// ---------------------------------------------------------------------------
// Developer Dashboard Console & Profile Settings
// ---------------------------------------------------------------------------
class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key});

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  Map<String, dynamic>? _userStats;
  bool _isStatsLoading = true;
  bool _isTraining = false;

  @override
  void initState() {
    super.initState();
    _fetchStats();
  }

  Future<void> _fetchStats() async {
    setState(() => _isStatsLoading = true);
    try {
      final response = await http.get(
        Uri.parse("${AppState.apiBaseUrl}/events/stats/me"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        setState(() {
          _userStats = jsonDecode(response.body);
          _isStatsLoading = false;
        });
      }
    } catch (_) {
      setState(() => _isStatsLoading = false);
    }
  }

  Future<void> _triggerRetrain() async {
    setState(() => _isTraining = true);
    try {
      final response = await http.post(
        Uri.parse("${AppState.apiBaseUrl}/recommendations/retrain"),
        headers: {"Authorization": "Bearer ${AppState.token}"},
      );
      if (response.statusCode == 200) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text("AI Recommendation Model Retraining triggered!")),
          );
        }
      }
    } catch (_) {}
    setState(() => _isTraining = false);
  }

  Future<void> _handleLogout() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('jwt_token');
    await prefs.remove('username');
    await prefs.remove('user_id');

    AppState.token = null;
    AppState.username = null;
    AppState.userId = null;

    if (mounted) {
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(builder: (_) => const LoginScreen()),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        title: const Text("Developer Console"),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // User Header InfoCard
            GlassCard(
              padding: const EdgeInsets.all(20.0),
              child: Row(
                children: [
                  CircleAvatar(
                    radius: 30,
                    backgroundColor: const Color(0xFF8B5CF6).withOpacity(0.12),
                    child: const Icon(Icons.face, size: 36, color: Color(0xFF8B5CF6)),
                  ),
                  const SizedBox(width: 16),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        AppState.username ?? "DemoUser",
                        style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                      ),
                      Text(
                        "User Database ID: ${AppState.userId}",
                        style: const TextStyle(color: Colors.white54, fontSize: 13),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),

            // User Interactive Stats
            const Text(
              "Cohorted Behavioral Logging",
              style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.white70),
            ),
            const SizedBox(height: 12),
            _isStatsLoading
                ? const Center(child: CircularProgressIndicator(color: Color(0xFF8B5CF6)))
                : _userStats == null
                    ? const Text("Unable to load activity logs")
                    : GridView.count(
                        shrinkWrap: true,
                        physics: const NeverScrollableScrollPhysics(),
                        crossAxisCount: 3,
                        crossAxisSpacing: 10,
                        mainAxisSpacing: 10,
                        childAspectRatio: 1.1,
                        children: [
                          _buildStatCard("Views", _userStats!["views"], Colors.blue),
                          _buildStatCard("Clicks", _userStats!["clicks"], Colors.teal),
                          _buildStatCard("Cart Adds", _userStats!["cart_adds"], Colors.orange),
                          _buildStatCard("Purchases", _userStats!["purchases"], Colors.green),
                          _buildStatCard("Searches", _userStats!["searches"], Colors.purple),
                          _buildStatCard("Total Logged", _userStats!["total_events"], Colors.indigo),
                        ],
                      ),
            const SizedBox(height: 24),

            // A/B Test Variant Debugger Status
            const Text(
              "A/B Testing Cohort Status",
              style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.white70),
            ),
            const SizedBox(height: 12),
            GlassCard(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              child: ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.science_outlined, color: Color(0xFFEC4899), size: 28),
                title: Text(
                  AppState.abVariant == null ? "Not Assigned (No Active Test)" : "Assigned Variant: ${AppState.abVariant}",
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                ),
                subtitle: Text("Experiment ID: ${AppState.abExperimentId ?? 'None'}", style: const TextStyle(fontSize: 12, color: Colors.white54)),
              ),
            ),
            const SizedBox(height: 32),

            // Developer options
            const Text(
              "Model Pipeline Controls",
              style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.white70),
            ),
            const SizedBox(height: 12),
            GlassCard(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text(
                    "Retrain Models",
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    "Triggers backend thread training for Collaborative Filtering (SVD) and Hybrid Factorization Machines (FM). Models will hot-swap instantly.",
                    style: TextStyle(fontSize: 11, color: Colors.white54),
                  ),
                  const SizedBox(height: 16),
                  Container(
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [Color(0xFF8B5CF6), Color(0xFF7C3AED)],
                      ),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: ElevatedButton.icon(
                      icon: _isTraining
                          ? const SizedBox(
                              height: 16,
                              width: 16,
                              child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2),
                            )
                          : const Icon(Icons.model_training, size: 18),
                      label: const Text("TRIGGER AI RETRAIN"),
                      style: ElevatedButton.styleFrom(
                        padding: const EdgeInsets.symmetric(vertical: 14),
                        backgroundColor: Colors.transparent,
                        foregroundColor: Colors.white,
                        shadowColor: Colors.transparent,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                      onPressed: _isTraining ? null : _triggerRetrain,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 36),

            ElevatedButton(
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 14),
                backgroundColor: const Color(0xFFEF4444).withOpacity(0.2),
                foregroundColor: const Color(0xFFFCA5A5),
                side: const BorderSide(color: Color(0xFFEF4444), width: 1.0),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
              onPressed: _handleLogout,
              child: const Text("LOG OUT SESSION", style: TextStyle(fontWeight: FontWeight.bold)),
            ),
            const SizedBox(height: 24),
          ],
        ),
      ),
    );
  }

  Widget _buildStatCard(String label, dynamic value, Color color) {
    return GlassCard(
      padding: const EdgeInsets.all(8.0),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Text(
            value.toString(),
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w900, color: color),
          ),
          const SizedBox(height: 4),
          Text(
            label,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 10, color: Colors.white54, fontWeight: FontWeight.bold),
          ),
        ],
      ),
    );
  }
}
