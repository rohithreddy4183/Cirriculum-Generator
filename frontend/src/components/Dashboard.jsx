import React, { useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Checkbox } from '@/components/ui/checkbox';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { ScrollArea } from '@/components/ui/scroll-area';
import { BookOpen, LogOut, Download, Loader2, Plus, FileText, Clock, Award, Eye, X } from 'lucide-react';
import axios from 'axios';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const Dashboard = ({ user, setUser }) => {
  const [view, setView] = useState('create');
  const [curricula, setCurricula] = useState([]);
  const [loading, setLoading] = useState(false);
  const [loadingCurricula, setLoadingCurricula] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewData, setPreviewData] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  
  const [formData, setFormData] = useState({
    subject: '',
    grade_level: '',
    duration: '',
    focus_areas: [],
    additional_notes: ''
  });

  const focusAreaOptions = [
    'Theory & Fundamentals',
    'Practical Applications',
    'Industry Tools & Technologies',
    'Research & Innovation',
    'Project-Based Learning',
    'Assessment & Evaluation',
    'Collaborative Learning',
    'Critical Thinking'
  ];

  useEffect(() => {
    if (view === 'history') {
      fetchCurricula();
    }
  }, [view]);

  const fetchCurricula = async () => {
    setLoadingCurricula(true);
    try {
      const response = await axios.get(`${API}/curriculum/my-curricula`, {
        withCredentials: true
      });
      setCurricula(response.data);
    } catch (error) {
      toast.error('Failed to load curricula');
    } finally {
      setLoadingCurricula(false);
    }
  };

  const handleLogout = async () => {
    try {
      await axios.post(`${API}/auth/logout`, {}, { withCredentials: true });
      setUser(null);
      window.location.href = '/';
    } catch (error) {
      toast.error('Logout failed');
    }
  };

  const handleFocusAreaToggle = (area) => {
    setFormData(prev => ({
      ...prev,
      focus_areas: prev.focus_areas.includes(area)
        ? prev.focus_areas.filter(a => a !== area)
        : [...prev.focus_areas, area]
    }));
  };

  const handleGenerate = async () => {
    if (!formData.subject || !formData.grade_level || !formData.duration || formData.focus_areas.length === 0) {
      toast.error('Please fill all required fields');
      return;
    }

    setLoading(true);
    try {
      const response = await axios.post(
        `${API}/curriculum/generate`,
        formData,
        { withCredentials: true }
      );
      
      toast.success('Curriculum generated successfully!');
      setFormData({
        subject: '',
        grade_level: '',
        duration: '',
        focus_areas: [],
        additional_notes: ''
      });
      setView('history');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to generate curriculum');
    } finally {
      setLoading(false);
    }
  };

  const handlePreview = async (curriculumId) => {
    setLoadingPreview(true);
    try {
      const response = await axios.get(
        `${API}/curriculum/${curriculumId}`,
        { withCredentials: true }
      );
      setPreviewData(response.data);
      setPreviewOpen(true);
    } catch (error) {
      toast.error('Failed to load preview');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleDownload = async (curriculumId, subject, gradeLevel) => {
    try {
      const response = await axios.get(
        `${API}/curriculum/${curriculumId}/download`,
        {
          withCredentials: true,
          responseType: 'blob'
        }
      );
      
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${subject}_${gradeLevel}_Curriculum.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      
      toast.success('PDF downloaded successfully!');
    } catch (error) {
      toast.error('Failed to download PDF');
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-100">
      {/* Header */}
      <header className="glass-effect border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-gradient-to-br from-blue-600 to-indigo-700 rounded-lg flex items-center justify-center">
              <BookOpen className="w-6 h-6 text-white" />
            </div>
            <span className="text-2xl font-bold bg-gradient-to-r from-blue-700 to-indigo-700 bg-clip-text text-transparent">
              CourseCrafter AI
            </span>
          </div>
          
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-3">
              <img
                src={user.picture || 'https://via.placeholder.com/40'}
                alt={user.name}
                className="w-10 h-10 rounded-full border-2 border-blue-200"
              />
              <div className="text-sm">
                <p className="font-medium text-gray-900">{user.name}</p>
                <p className="text-gray-500 text-xs">{user.email}</p>
              </div>
            </div>
            <Button
              onClick={handleLogout}
              variant="outline"
              className="border-gray-300 hover:bg-red-50 hover:text-red-600 hover:border-red-300"
              data-testid="logout-button"
            >
              <LogOut className="w-4 h-4 mr-2" />
              Logout
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Navigation Tabs */}
        <div className="flex gap-4 mb-8">
          <Button
            onClick={() => setView('create')}
            variant={view === 'create' ? 'default' : 'outline'}
            className={view === 'create' ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white' : ''}
            data-testid="create-tab"
          >
            <Plus className="w-4 h-4 mr-2" />
            Create Curriculum
          </Button>
          <Button
            onClick={() => setView('history')}
            variant={view === 'history' ? 'default' : 'outline'}
            className={view === 'history' ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white' : ''}
            data-testid="history-tab"
          >
            <FileText className="w-4 h-4 mr-2" />
            My Curricula
          </Button>
        </div>

        {/* Create View */}
        {view === 'create' && (
          <div className="fade-in">
            <Card className="shadow-xl border-0 bg-white/80 backdrop-blur-sm">
              <CardHeader>
                <CardTitle className="text-2xl text-gray-900">Design Your Curriculum</CardTitle>
                <p className="text-gray-600">AI-powered multi-agent system will create a comprehensive curriculum</p>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="grid md:grid-cols-2 gap-6">
                  <div>
                    <Label htmlFor="subject" className="text-gray-700 font-medium">Subject / Course Name *</Label>
                    <Input
                      id="subject"
                      placeholder="e.g., Advanced Machine Learning"
                      value={formData.subject}
                      onChange={(e) => setFormData({ ...formData, subject: e.target.value })}
                      className="mt-2"
                      data-testid="subject-input"
                    />
                  </div>

                  <div>
                    <Label htmlFor="grade-level" className="text-gray-700 font-medium">Grade / Education Level *</Label>
                    <Select
                      value={formData.grade_level}
                      onValueChange={(value) => setFormData({ ...formData, grade_level: value })}
                    >
                      <SelectTrigger className="mt-2" data-testid="grade-level-select">
                        <SelectValue placeholder="Select level" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="Elementary (K-5)">Elementary (K-5)</SelectItem>
                        <SelectItem value="Middle School (6-8)">Middle School (6-8)</SelectItem>
                        <SelectItem value="High School (9-12)">High School (9-12)</SelectItem>
                        <SelectItem value="Undergraduate">Undergraduate</SelectItem>
                        <SelectItem value="Graduate">Graduate</SelectItem>
                        <SelectItem value="Professional Development">Professional Development</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div>
                    <Label htmlFor="duration" className="text-gray-700 font-medium">Course Duration *</Label>
                    <Select
                      value={formData.duration}
                      onValueChange={(value) => setFormData({ ...formData, duration: value })}
                    >
                      <SelectTrigger className="mt-2" data-testid="duration-select">
                        <SelectValue placeholder="Select duration" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="4 weeks">4 weeks</SelectItem>
                        <SelectItem value="8 weeks">8 weeks (1 quarter)</SelectItem>
                        <SelectItem value="12 weeks">12 weeks</SelectItem>
                        <SelectItem value="16 weeks">16 weeks (1 semester)</SelectItem>
                        <SelectItem value="24 weeks">24 weeks</SelectItem>
                        <SelectItem value="32 weeks">32 weeks (Full year)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div>
                  <Label className="text-gray-700 font-medium mb-3 block">Focus Areas * (Select at least one)</Label>
                  <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
                    {focusAreaOptions.map((area) => (
                      <div key={area} className="flex items-center space-x-2">
                        <Checkbox
                          id={area}
                          checked={formData.focus_areas.includes(area)}
                          onCheckedChange={() => handleFocusAreaToggle(area)}
                          data-testid={`focus-area-${area.toLowerCase().replace(/\s+/g, '-')}`}
                        />
                        <label
                          htmlFor={area}
                          className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70 cursor-pointer"
                        >
                          {area}
                        </label>
                      </div>
                    ))}
                  </div>
                </div>

                <div>
                  <Label htmlFor="notes" className="text-gray-700 font-medium">Additional Notes (Optional)</Label>
                  <Textarea
                    id="notes"
                    placeholder="Any specific requirements, teaching constraints, or special considerations..."
                    value={formData.additional_notes}
                    onChange={(e) => setFormData({ ...formData, additional_notes: e.target.value })}
                    className="mt-2 min-h-[100px]"
                    data-testid="additional-notes-input"
                  />
                </div>

                <Button
                  onClick={handleGenerate}
                  disabled={loading}
                  className="w-full bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white py-6 text-lg"
                  data-testid="generate-button"
                >
                  {loading ? (
                    <>
                      <Loader2 className="w-5 h-5 mr-2 animate-spin" />
                      Generating Curriculum...
                    </>
                  ) : (
                    <>
                      <Award className="w-5 h-5 mr-2" />
                      Generate Curriculum with AI
                    </>
                  )}
                </Button>
              </CardContent>
            </Card>
          </div>
        )}

        {/* Preview Dialog */}
        <Dialog open={previewOpen} onOpenChange={setPreviewOpen}>
          <DialogContent className="max-w-5xl max-h-[90vh]">
            <DialogHeader>
              <DialogTitle className="text-2xl font-bold text-gray-900">
                {previewData?.subject} - Curriculum Preview
              </DialogTitle>
              <DialogDescription>
                {previewData?.grade_level} | {previewData?.duration}
              </DialogDescription>
            </DialogHeader>
            
            {loadingPreview ? (
              <div className="text-center py-12">
                <Loader2 className="w-12 h-12 animate-spin mx-auto text-blue-600" />
                <p className="mt-4 text-gray-600">Loading preview...</p>
              </div>
            ) : previewData && (
              <ScrollArea className="h-[70vh] pr-4">
                <div className="space-y-6">
                  {/* Course Overview */}
                  <div>
                    <h3 className="text-xl font-semibold text-gray-900 mb-2">Course Overview</h3>
                    <p className="text-gray-700 leading-relaxed">{previewData.course_overview}</p>
                  </div>

                  {/* Learning Outcomes */}
                  {previewData.learning_outcomes?.length > 0 && (
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-2">Learning Outcomes</h3>
                      <ul className="space-y-2">
                        {previewData.learning_outcomes.map((outcome, idx) => {
                          const outcomeText = typeof outcome === 'string' ? outcome : 
                                            (outcome?.description || outcome?.title || JSON.stringify(outcome));
                          return (
                            <li key={idx} className="flex gap-2 text-gray-700">
                              <span className="text-blue-600">•</span>
                              <span>{outcomeText}</span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}

                  {/* Modules */}
                  {previewData.modules?.length > 0 && (
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-3">Course Modules</h3>
                      <div className="space-y-4">
                        {previewData.modules.map((module, idx) => (
                          <div key={idx} className="border-l-4 border-blue-500 pl-4 py-2">
                            <h4 className="text-lg font-semibold text-gray-800">
                              Module {idx + 1}: {typeof module.title === 'string' ? module.title : (module.title?.title || 'Module')}
                            </h4>
                            <p className="text-sm text-gray-600 mb-1">
                              Duration: {typeof module.duration_weeks === 'string' ? module.duration_weeks : (module.duration_weeks?.duration || 'N/A')}
                            </p>
                            <p className="text-gray-700 mb-2">
                              {typeof module.description === 'string' ? module.description : (module.description?.description || 'No description')}
                            </p>
                            {module.learning_objectives?.length > 0 && (
                              <div className="mt-2">
                                <p className="text-sm font-medium text-gray-700">Learning Objectives:</p>
                                <ul className="ml-4 mt-1 space-y-1">
                                  {module.learning_objectives.map((obj, objIdx) => {
                                    const objText = typeof obj === 'string' ? obj : 
                                                  (obj?.objective || obj?.description || obj?.title || JSON.stringify(obj));
                                    return (
                                      <li key={objIdx} className="text-sm text-gray-600">
                                        • {objText}
                                      </li>
                                    );
                                  })}
                                </ul>
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Industry Trends */}
                  {previewData.trends?.length > 0 && (
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-2">Industry Trends</h3>
                      <ul className="space-y-2">
                        {previewData.trends.map((trend, idx) => {
                          const trendText = typeof trend === 'string' ? trend : 
                                          (trend?.trend || trend?.description || trend?.title || JSON.stringify(trend));
                          return (
                            <li key={idx} className="flex gap-2 text-gray-700">
                              <span className="text-green-600">•</span>
                              <span>{trendText}</span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}

                  {/* Recommended Tools */}
                  {previewData.tools?.length > 0 && (
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-2">Recommended Tools</h3>
                      <ul className="space-y-2">
                        {previewData.tools.map((tool, idx) => {
                          const toolText = typeof tool === 'string' ? tool : 
                                         (tool?.tool || tool?.name || tool?.description || JSON.stringify(tool));
                          return (
                            <li key={idx} className="flex gap-2 text-gray-700">
                              <span className="text-purple-600">•</span>
                              <span>{toolText}</span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}

                  {/* Quality Review */}
                  {previewData.quality_score && (
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-2">Quality Assessment</h3>
                      <p className="text-gray-700 mb-3">
                        <span className="font-semibold">Score:</span> {previewData.quality_score}/10
                      </p>
                      {previewData.strengths?.length > 0 && (
                        <div className="mb-3">
                          <p className="font-medium text-gray-800 mb-1">Strengths:</p>
                          <ul className="space-y-1">
                            {previewData.strengths.map((strength, idx) => {
                              const strengthText = typeof strength === 'string' ? strength : 
                                                 (strength?.strength || strength?.description || JSON.stringify(strength));
                              return (
                                <li key={idx} className="text-gray-700 text-sm">
                                  ✓ {strengthText}
                                </li>
                              );
                            })}
                          </ul>
                        </div>
                      )}
                      {previewData.recommendations?.length > 0 && (
                        <div>
                          <p className="font-medium text-gray-800 mb-1">Recommendations:</p>
                          <ul className="space-y-1">
                            {previewData.recommendations.map((rec, idx) => {
                              const recText = typeof rec === 'string' ? rec : 
                                            (rec?.recommendation || rec?.description || JSON.stringify(rec));
                              return (
                                <li key={idx} className="text-gray-700 text-sm">
                                  → {recText}
                                </li>
                              );
                            })}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}
                </div>
                
                <div className="mt-6 pt-4 border-t flex justify-end gap-3">
                  <Button
                    onClick={() => setPreviewOpen(false)}
                    variant="outline"
                  >
                    Close
                  </Button>
                  <Button
                    onClick={() => {
                      handleDownload(previewData.id, previewData.subject, previewData.grade_level);
                      setPreviewOpen(false);
                    }}
                    className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700 text-white"
                  >
                    <Download className="w-4 h-4 mr-2" />
                    Download PDF
                  </Button>
                </div>
              </ScrollArea>
            )}
          </DialogContent>
        </Dialog>

        {/* History View */}
        {view === 'history' && (
          <div className="fade-in">
            {loadingCurricula ? (
              <div className="text-center py-12">
                <Loader2 className="w-12 h-12 animate-spin mx-auto text-blue-600" />
                <p className="mt-4 text-gray-600">Loading curricula...</p>
              </div>
            ) : curricula.length === 0 ? (
              <Card className="shadow-xl border-0 bg-white/80 backdrop-blur-sm text-center py-12">
                <FileText className="w-16 h-16 mx-auto text-gray-400 mb-4" />
                <h3 className="text-xl font-semibold text-gray-900 mb-2">No Curricula Yet</h3>
                <p className="text-gray-600 mb-6">Create your first AI-powered curriculum to get started</p>
                <Button
                  onClick={() => setView('create')}
                  className="bg-gradient-to-r from-blue-600 to-indigo-600 text-white"
                >
                  Create Curriculum
                </Button>
              </Card>
            ) : (
              <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
                {curricula.map((curriculum) => (
                  <Card
                    key={curriculum.id}
                    className="shadow-lg hover:shadow-xl transition-all border-0 bg-white/80 backdrop-blur-sm"
                    data-testid={`curriculum-card-${curriculum.id}`}
                  >
                    <CardHeader>
                      <CardTitle className="text-lg text-gray-900">{curriculum.subject}</CardTitle>
                      <div className="flex items-center gap-2 text-sm text-gray-600">
                        <Clock className="w-4 h-4" />
                        {new Date(curriculum.created_at).toLocaleDateString()}
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="space-y-2 text-sm">
                        <p className="text-gray-600">
                          <span className="font-medium">Level:</span> {curriculum.grade_level}
                        </p>
                        <p className="text-gray-600">
                          <span className="font-medium">Duration:</span> {curriculum.duration}
                        </p>
                        <div>
                          <p className="font-medium text-gray-700 mb-1">Focus Areas:</p>
                          <div className="flex flex-wrap gap-1">
                            {curriculum.focus_areas.slice(0, 3).map((area, idx) => (
                              <span
                                key={idx}
                                className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded-full"
                              >
                                {area}
                              </span>
                            ))}
                            {curriculum.focus_areas.length > 3 && (
                              <span className="text-xs px-2 py-1 bg-gray-100 text-gray-600 rounded-full">
                                +{curriculum.focus_areas.length - 3} more
                              </span>
                            )}
                          </div>
                        </div>
                      </div>

                      <div className="flex gap-2">
                        <Button
                          onClick={() => handlePreview(curriculum.id)}
                          className="flex-1 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white"
                          data-testid={`preview-button-${curriculum.id}`}
                        >
                          <Eye className="w-4 h-4 mr-2" />
                          Preview
                        </Button>
                        <Button
                          onClick={() => handleDownload(curriculum.id, curriculum.subject, curriculum.grade_level)}
                          className="flex-1 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700 text-white"
                          data-testid={`download-button-${curriculum.id}`}
                        >
                          <Download className="w-4 h-4 mr-2" />
                          PDF
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
};

export default Dashboard;