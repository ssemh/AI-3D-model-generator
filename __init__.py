bl_info = {
    "name": "AI 3D Yazıcı Model Oluşturucu",
    "author": "Your Name",
    "version": (1, 0, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar > AI 3D Model",
    "description": "Yapay zeka kullanarak 3D yazıcı modelleri oluşturun",
    "category": "3D Print",
}

import bpy
from bpy.props import StringProperty, FloatProperty, IntProperty, BoolProperty, EnumProperty
from bpy.types import Panel, Operator, PropertyGroup
from . import ai_integration
from . import model_generator
from . import tripo_ai

# Eklenti ayarları
class AI3DPrintSettings(PropertyGroup):
    """Eklenti ayarları için property group"""
    api_key: StringProperty(
        name="API Anahtarı",
        description="AI servisi API anahtarı",
        default="",
        subtype='PASSWORD'
    )
    
    api_provider: EnumProperty(
        name="API Sağlayıcı",
        description="Kullanılacak AI servisi",
        default="tripo",
        items=(
            ("tripo", "Tripo AI (3D Model)", "Gerçek 3D model oluşturur - ÖNERİLEN"),
            ("gemini", "Google Gemini", "Google Gemini API kullan"),
            ("openai", "OpenAI", "OpenAI GPT-4 API kullan"),
            ("anthropic", "Anthropic Claude", "Anthropic Claude API kullan"),
        )
    )
    
    model_prompt: StringProperty(
        name="Model Açıklaması",
        description="Oluşturulacak 3D model için açıklama",
        default="Küçük bir vazo",
        maxlen=500
    )
    
    model_scale: FloatProperty(
        name="Ölçek",
        description="Model ölçeği (cm)",
        default=10.0,
        min=0.1,
        max=100.0
    )
    
    wall_thickness: FloatProperty(
        name="Duvar Kalınlığı",
        description="3D yazıcı için duvar kalınlığı (mm)",
        default=2.0,
        min=0.5,
        max=10.0
    )
    
    infill_percentage: IntProperty(
        name="Dolgu Yüzdesi",
        description="Model dolgu yüzdesi",
        default=20,
        min=0,
        max=100
    )
    
    generate_support: BoolProperty(
        name="Destek Yapısı",
        description="Destek yapısı oluştur",
        default=False
    )

# Operatör: AI ile model oluştur
class AI3D_OT_GenerateModel(Operator):
    """AI kullanarak 3D model oluştur"""
    bl_idname = "ai3d.generate_model"
    bl_label = "Model Oluştur"
    bl_description = "AI kullanarak 3D yazıcı modeli oluştur"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        settings = context.scene.ai3d_settings
        
        if not settings.api_key:
            self.report({'ERROR'}, "Lütfen API anahtarını girin!")
            return {'CANCELLED'}
        
        if not settings.model_prompt:
            self.report({'ERROR'}, "Lütfen model açıklaması girin!")
            return {'CANCELLED'}
        
        # AI'dan model oluştur
        try:
            self.report({'INFO'}, "AI ile model oluşturuluyor...")
            
            # Tripo AI kullanılıyorsa (gerçek 3D model)
            if settings.api_provider == "tripo":
                model_path = tripo_ai.generate_3d_model(
                    settings.api_key,
                    settings.model_prompt,
                    "obj"
                )
                
                # Model dosyasını Blender'a import et
                model_generator.import_model(
                    context,
                    model_path,
                    settings.model_scale,
                    settings.wall_thickness,
                    settings.infill_percentage,
                    settings.generate_support
                )
            else:
                # Diğer AI'lar (parametre tabanlı)
                model_params = ai_integration.generate_model_params(
                    settings.api_key,
                    settings.api_provider,
                    settings.model_prompt
                )
                
                # 3D modeli oluştur
                model_generator.create_model(
                    context,
                    model_params,
                    settings.model_scale,
                    settings.wall_thickness,
                    settings.infill_percentage,
                    settings.generate_support
                )
            
            # Model dosyası yolunu mesajda göster
            import os
            if settings.api_provider == "tripo":
                # Model dosyası yolunu bul (tripo_ai'den dönen path)
                model_path = tripo_ai.generate_3d_model.__defaults__ if hasattr(tripo_ai.generate_3d_model, '__defaults__') else None
                # Bu bilgiyi konsoldan almak daha iyi, şimdilik genel mesaj
                self.report({'INFO'}, f"Model başarıyla oluşturuldu! Dosya geçici klasörde kaydedildi.")
            else:
                self.report({'INFO'}, "Model başarıyla oluşturuldu!")
            
            # Konsolda model dosyası yolunu göster
            print("\n" + "="*50)
            print("✅ MODEL BAŞARIYLA OLUŞTURULDU!")
            print("="*50)
            print("💡 İpucu: Model dosyası geçici klasörde kaydedildi.")
            print("   Windows: C:\\Users\\[KullanıcıAdı]\\AppData\\Local\\Temp\\")
            print("   Dosya adı: tripo_model_*.obj veya tripo_model_*.glb")
            print("="*50 + "\n")
            
            return {'FINISHED'}
            
        except Exception as e:
            self.report({'ERROR'}, f"Hata: {str(e)}")
            return {'CANCELLED'}

# Operatör: Mevcut seçili objeyi optimize et
class AI3D_OT_OptimizeModel(Operator):
    """Seçili modeli 3D yazıcı için optimize et"""
    bl_idname = "ai3d.optimize_model"
    bl_label = "Modeli Optimize Et"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        if not context.selected_objects:
            self.report({'ERROR'}, "Lütfen bir obje seçin!")
            return {'CANCELLED'}
        
        settings = context.scene.ai3d_settings
        
        try:
            model_generator.optimize_for_3d_print(
                context.selected_objects[0],
                settings.wall_thickness,
                settings.infill_percentage,
                settings.generate_support
            )
            
            self.report({'INFO'}, "Model optimize edildi!")
            return {'FINISHED'}
            
        except Exception as e:
            self.report({'ERROR'}, f"Hata: {str(e)}")
            return {'CANCELLED'}

# Panel: UI
class AI3D_PT_Panel(Panel):
    """AI 3D Model Oluşturucu Panel"""
    bl_label = "AI 3D Yazıcı Model Oluşturucu"
    bl_idname = "AI3D_PT_Panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "AI 3D Model"
    
    def draw(self, context):
        layout = self.layout
        settings = context.scene.ai3d_settings
        
        # API Ayarları
        box = layout.box()
        box.label(text="API Ayarları", icon='SETTINGS')
        box.prop(settings, "api_provider")
        box.prop(settings, "api_key")
        
        # Model Ayarları
        box = layout.box()
        box.label(text="Model Ayarları", icon='MESH_DATA')
        box.prop(settings, "model_prompt")
        box.prop(settings, "model_scale")
        
        # Ana Buton - Hemen Model Ayarlarından sonra
        layout.separator()
        col = layout.column(align=False)
        col.scale_y = 2.0
        col.operator("ai3d.generate_model", text="Model Oluştur", icon='ADD')
        
        # 3D Yazıcı Ayarları
        layout.separator()
        box = layout.box()
        box.label(text="3D Yazıcı Ayarları", icon='MODIFIER')
        box.prop(settings, "wall_thickness")
        box.prop(settings, "infill_percentage")
        box.prop(settings, "generate_support")
        
        # İkinci buton
        layout.separator()
        layout.operator("ai3d.optimize_model", text="Modeli Optimize Et", icon='MODIFIER_ON')

# Kayıt fonksiyonları
classes = (
    AI3DPrintSettings,
    AI3D_OT_GenerateModel,
    AI3D_OT_OptimizeModel,
    AI3D_PT_Panel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ai3d_settings = bpy.props.PointerProperty(type=AI3DPrintSettings)

def unregister():
    for cls in classes:
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.ai3d_settings

if __name__ == "__main__":
    register()

